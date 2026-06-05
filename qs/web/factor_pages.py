"""因子分析 Web 页面 — IC 趋势图 + 因子评级表。

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse

from qs.storage.paths import StoragePath
from qs.web.nav import _SEARCH_SELECT_JS, _SHARED_CSS, _build_nav, _build_search_select

__all__ = ["router"]

router = APIRouter(tags=["factor"])

# 因子英文名 → 中文描述
_FACTOR_NAMES: dict[str, str] = {
    "momentum_20d": "20日动量（1个月涨跌幅）",
    "momentum_60d": "60日动量（3个月涨跌幅）",
    "momentum_120d": "120日动量（半年涨跌幅）",
    "reversal_5d": "5日反转（短期逆向指标）",
    "hist_volatility_20d": "20日历史波动率",
    "atr_ratio_14d": "14日ATR比率（真实波幅）",
    "volume_ratio_20d": "20日量比（成交量异动）",
    "turnover_proxy_20d": "20日换手率代理",
    "volume_price_div_20d": "20日量价背离",
    "rsi_14d": "RSI相对强弱指标（14日）",
    "boll_pos_20d": "布林带位置（20日）",
    "roc_12d": "ROC变化率（12日）",
    "liquidity_20d": "20日流动性",
    "price_level": "价格水平（相对高低）",
}

_PAGE_HELP = """
<div class="page-help">
<h4>这个页面解决什么问题</h4>
<p>回答一个问题：<b>哪些指标（因子）能预测股价涨跌？</b>
因子就是"打分指标"，比如"过去20天涨了多少"。如果某个因子和未来收益有相关性，
说明它有预测力。这个页面帮你找出哪些因子有用，为后续 ML 选股提供依据。</p>
<h4>结果怎么看</h4>
<ul>
<li><b>IC 均值</b>：预测力强度。> 0.03 算有效，越大越好。负数说明反向相关</li>
<li><b>IR</b>：预测力的稳定性。越高说明不是时灵时不灵</li>
<li><b>胜率</b>：有效天数占比。> 50% 说明多数时候管用</li>
<li><b>评级</b>：A=优秀 B=良好 C=一般 D=无效。单股上 D 很正常，不用纠结</li>
</ul>
<h4>使用说明</h4>
<ol>
<li>先到「数据管理」页面下载原始数据并计算因子</li>
<li>回到本页，选择标的，点击「分析」</li>
<li>点击「详情」查看单个因子的 IC 时序走势（IC 线长期在零线上方 = 持续有效）</li>
</ol>
</div>
"""


def _get_available_symbols() -> list[str]:
    """获取有因子数据的标的。"""
    paths = StoragePath()
    symbols: list[str] = []
    for p in sorted(paths.factors_dir.glob("*_factors.parquet")):
        # 文件名格式: {symbol}_{timeframe}_factors.parquet
        parts = p.stem.split("_")
        if len(parts) >= 2:
            sym = parts[0]
            symbols.append(sym)
    return symbols


@router.get("/factor", response_class=HTMLResponse)
async def factor_page(
    symbol: str = Query("", help="标的代码"),
    universe: str = Query("", help="股票池（hs300/zz500）"),
) -> Any:
    """因子分析主页。"""
    symbols = _get_available_symbols()
    sym_opts = [(s, s) for s in symbols]
    sym_select = _build_search_select("symbol", sym_opts, symbol, placeholder="输入代码搜索标的...")

    result_html = ""
    next_step = ""
    if symbol:
        result_html = _analyze_single(symbol)
        next_step = (
            '<div class="next-step">'
            '<span class="arrow">\u2192</span>'
            '下一步：<a href="/data/batch">批量下载沪深300数据</a>，'
            "准备做 ML 选股和轮动回测"
            "</div>"
        )

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>因子分析 — qs</title>
<style>{_SHARED_CSS}</style></head><body>
{_build_nav("/factor")}
<div class="card">
<form action="/factor" method="get">
<div class="grid">
<div><label>标的</label>{sym_select}</div>
<div><label>或 股票池</label><select name="universe">
<option value="">单股分析</option>
<option value="hs300"{" selected" if universe == "hs300" else ""}>沪深300</option>
<option value="zz500"{" selected" if universe == "zz500" else ""}>中证500</option>
</select></div>
<div><label>&nbsp;</label><button type="submit">分析</button></div>
</div></form></div>
{result_html}
{next_step}
<div class="card" style="color:#888;text-align:center;">
共 {len(symbols)} 只标的有因子数据
</div>
{_PAGE_HELP}
{_SEARCH_SELECT_JS}
</body></html>"""


def _analyze_single(symbol: str) -> str:
    """单股因子分析。"""
    from qs.commons.types import Symbol as Sym
    from qs.factor.analysis.ic import ICAnalyzer
    from qs.factor.store import FactorStore
    from qs.storage.paths import StoragePath

    paths = StoragePath()
    fs = FactorStore(paths.factors_dir)

    try:
        df = fs.load(Sym(symbol), "day")
    except FileNotFoundError:
        return '<div class="card" style="color:#ef4444;">因子数据不存在</div>'

    ohlcv_cols = {"date", "open", "high", "low", "close", "volume", "amount", "adjust_factor"}
    factor_cols = [c for c in df.columns if c not in ohlcv_cols]

    if "close" not in df.columns:
        return '<div class="card" style="color:#ef4444;">无收盘价数据</div>'

    ic_analyzer = ICAnalyzer(forward_period=20)
    rows = ""
    for col in factor_cols:
        ic = ic_analyzer.analyze(df[col], df["close"])
        grade_colors = {"A": "#22c55e", "B": "#eab308", "C": "#f97316", "D": "#ef4444"}
        gc = grade_colors.get(ic.grade, "#888")
        cn_name = _FACTOR_NAMES.get(col, col)
        rows += (
            f"<tr>"
            f"<td>{cn_name}<br><span class='text-muted'>{col}</span></td>"
            f"<td>{ic.mean:+.4f}</td>"
            f"<td>{ic.ir:+.4f}</td>"
            f"<td>{ic.win_rate:.1%}</td>"
            f"<td style='color:{gc};font-weight:600'>{ic.grade}</td>"
            f"<td><a href='/factor/detail?symbol={symbol}&name={col}'>详情</a></td>"
            f"</tr>"
        )

    return f"""<div class="card">
<h2>因子评级 — {symbol}（{len(factor_cols)} 个因子）</h2>
<table>
<tr><th>因子</th><th>IC均值</th><th>IR</th><th>胜率</th><th>评级</th><th>操作</th></tr>
{rows}
</table></div>"""


@router.get("/factor/detail", response_class=HTMLResponse)
async def factor_detail(
    symbol: str = Query(...),
    name: str = Query(...),
) -> Any:
    """单因子详情页。"""
    from qs.commons.types import Symbol as Sym
    from qs.factor.analysis.ic import ICAnalyzer
    from qs.factor.store import FactorStore
    from qs.storage.paths import StoragePath

    paths = StoragePath()
    fs = FactorStore(paths.factors_dir)

    try:
        df = fs.load(Sym(symbol), "day")
    except FileNotFoundError:
        return "<h2>数据不存在</h2><a href='/factor'>返回</a>"

    if name not in df.columns or "close" not in df.columns:
        return f"<h2>因子 {name} 不存在</h2><a href='/factor'>返回</a>"

    ic_analyzer = ICAnalyzer(forward_period=20)
    ic = ic_analyzer.analyze(df[name], df["close"])

    # IC 时序数据
    ic_data = ""
    if len(ic.ic_values) > 0:
        points = [
            f"{{date:'{d}',ic:{v:.4f}}}"
            for d, v in zip(ic.ic_values.index, ic.ic_values.values, strict=True)
        ]
        ic_data = "[" + ",".join(points) + "]"

    grade_colors = {"A": "#22c55e", "B": "#eab308", "C": "#f97316", "D": "#ef4444"}
    gc = grade_colors.get(ic.grade, "#888")
    cn_name = _FACTOR_NAMES.get(name, name)

    # 因子通俗解释
    _factor_explain: dict[str, str] = {
        "momentum_20d": "这只股票过去 20 天涨了多少。涨得多说明近期势头强，可能继续涨（也可能要回调）。",
        "momentum_60d": "这只股票过去 60 天（约 3 个月）涨了多少。比 20 天动量看的时间更长，更稳定。",
        "momentum_120d": "这只股票过去 120 天（约半年）涨了多少。长期趋势指标，适合中线策略。",
        "reversal_5d": "短期逆向指标：过去 5 天跌得多的，接下来可能反弹；涨得多的，可能回落。短线参考。",
        "hist_volatility_20d": "过去 20 天股价波动的剧烈程度。波动大 = 风险高但机会多，波动小 = 相对平稳。",
        "atr_ratio_14d": "真实波幅比率：衡量每天实际涨跌幅度（考虑跳空高开/低开）。越大说明越活跃。",
        "volume_ratio_20d": "最近 20 天的平均成交量 vs 之前。数值 > 1 说明近期成交比以前活跃，可能有大资金进出。",
        "turnover_proxy_20d": "换手率的替代指标：衡量股票交易有多频繁。换手高 = 很多人买卖，流动性好。",
        "volume_price_div_20d": "量价背离：价格涨但成交量萎缩，可能是\u201c虚涨\u201d；价格跌但放量，可能是\u201c诱空\u201d。",
        "rsi_14d": "RSI 相对强弱指标（0~100）：> 70 可能涨过头了（超买），< 30 可能跌过头了（超卖）。",
        "boll_pos_20d": "布林带位置：当前价在布林带中的相对位置。接近上轨 = 偏贵，接近下轨 = 偏便宜。",
        "roc_12d": "12 天变化率：当前价格相对 12 天前的涨跌幅。正值 = 上涨，负值 = 下跌。",
        "liquidity_20d": "20 天流动性指标：衡量这只股票好不好买卖。流动性差的股票，想卖可能卖不掉。",
        "price_level": "价格水平：当前价格在历史价格中的相对位置。高 = 接近历史高价，低 = 接近历史低价。",
    }
    factor_explain = _factor_explain.get(name, "")

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>{cn_name} — {symbol}</title>
<style>{_SHARED_CSS}</style></head><body>
{_build_nav("/factor")}
<p class="text-muted" style="margin:-1rem 0 1rem">{name}</p>
<div class="card" style="display:grid;grid-template-columns:repeat(4,1fr);gap:1rem;text-align:center">
<div><div style="font-size:1.5rem;color:{gc};font-weight:600">{ic.grade}</div><div style="color:#888">评级</div></div>
<div><div style="font-size:1.5rem">{ic.mean:+.4f}</div><div style="color:#888">IC均值（预测力）</div></div>
<div><div style="font-size:1.5rem">{ic.ir:+.4f}</div><div style="color:#888">IR（稳定性）</div></div>
<div><div style="font-size:1.5rem">{ic.win_rate:.1%}</div><div style="color:#888">胜率</div></div>
</div>
{f'<div class="card"><p><b>这个因子是什么：</b>{factor_explain}</p></div>' if factor_explain else ""}
<div class="card">
<h2>IC 时序（预测力随时间的变化趋势）</h2>
<canvas id="chart"></canvas>
</div>
<div class="page-help">
<h4>这些指标什么意思</h4>
<ul>
<li><b>评级</b>：A=优秀 B=良好 C=一般 D=无效。这是对这个因子预测能力的综合评价</li>
<li><b>IC 均值（预测力）</b>：这个因子对股票未来收益的预测强度。正数越大越准，负数说明反向有效，接近 0 说明没预测力</li>
<li><b>IR（稳定性）</b>：预测力是不是稳定的。IR 高说明不是时灵时不灵，而是持续有效</li>
<li><b>胜率</b>：这个因子预测\u201c对\u201d的天数占总天数的比例。> 50% 说明多数时候管用</li>
</ul>
<h4>这张图怎么看</h4>
<p>IC（信息系数）衡量这个因子每天对收益的预测力。图中每个点是一天的 IC 值。</p>
<ul>
<li><b>IC 线在零线上方</b>：因子这天预测对了，涨的时候确实涨了</li>
<li><b>IC 线在零线下方</b>：因子这天预测反了</li>
<li><b>长期在零线上方</b>：因子持续有效，值得用</li>
<li><b>围绕零线上下波动</b>：因子时灵时不灵，参考价值有限</li>
</ul>
<p>虚线是零线。如果 IC 线大部分时间在零线上方，说明这个因子对这只股票有预测力。</p>
</div>
<script>
const data = {ic_data};
const canvas = document.getElementById("chart");
if (canvas && data.length) {{
const ctx = canvas.getContext("2d");
canvas.width = canvas.offsetWidth * 2;
canvas.height = 600;
const w = canvas.width, h = canvas.height, pad = 80;
const vals = data.map(d => d.ic);
const mn = Math.min(...vals, 0), mx = Math.max(...vals, 0);
const rng = mx - mn || 1;
ctx.strokeStyle = "#333"; ctx.lineWidth = 1;
ctx.beginPath();
ctx.moveTo(pad, pad); ctx.lineTo(pad, h-pad); ctx.lineTo(w-pad, h-pad);
ctx.stroke();
// 零线
const zero_y = h - pad - ((0 - mn) / rng) * (h - 2*pad);
ctx.strokeStyle = "#444"; ctx.setLineDash([5,5]);
ctx.beginPath(); ctx.moveTo(pad, zero_y); ctx.lineTo(w-pad, zero_y); ctx.stroke();
ctx.setLineDash([]);
// IC 线
ctx.strokeStyle = "#2563eb"; ctx.lineWidth = 3;
ctx.beginPath();
data.forEach((d, i) => {{
  const x = pad + (i / (data.length-1)) * (w - 2*pad);
  const y = h - pad - ((d.ic - mn) / rng) * (h - 2*pad);
  i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
}});
ctx.stroke();
ctx.fillStyle = "#888"; ctx.font = "24px sans-serif";
ctx.fillText(mx.toFixed(2), 10, pad+20);
ctx.fillText(mn.toFixed(2), 10, h-pad);
}}
</script>
</body></html>"""


@router.get("/api/factor/analysis")
async def api_factor_analysis(symbol: str = Query(...)) -> dict[str, Any]:
    """API: 单股因子分析结果。"""
    from qs.commons.types import Symbol as Sym
    from qs.factor.analysis.ic import ICAnalyzer
    from qs.factor.store import FactorStore
    from qs.storage.paths import StoragePath

    paths = StoragePath()
    fs = FactorStore(paths.factors_dir)

    try:
        df = fs.load(Sym(symbol), "day")
    except FileNotFoundError:
        return {"error": f"因子数据不存在: {symbol}"}

    ohlcv_cols = {"date", "open", "high", "low", "close", "volume", "amount", "adjust_factor"}
    factor_cols = [c for c in df.columns if c not in ohlcv_cols]

    if "close" not in df.columns:
        return {"error": "无收盘价"}

    ic_analyzer = ICAnalyzer(forward_period=20)
    results = []
    for col in factor_cols:
        ic = ic_analyzer.analyze(df[col], df["close"])
        results.append(
            {
                "factor": col,
                "ic_mean": ic.mean,
                "ir": ic.ir,
                "win_rate": ic.win_rate,
                "grade": ic.grade,
            }
        )

    return {"symbol": symbol, "factors": results}
