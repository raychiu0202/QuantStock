"""因子分析 Web 页面 — IC 趋势图 + 因子评级表。

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse

from qs.storage.paths import StoragePath
from qs.web.nav import _SHARED_CSS, _build_nav

__all__ = ["router"]

router = APIRouter(tags=["factor"])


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
    sym_opts = "".join(
        f'<option value="{s}"{" selected" if s == symbol else ""}>{s}</option>' for s in symbols
    )

    result_html = ""
    if symbol:
        result_html = _analyze_single(symbol)

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>因子分析 — qs</title>
<style>{_SHARED_CSS}</style></head><body>
{_build_nav("/factor")}
<h1>因子分析</h1>
<div class="card">
<form action="/factor" method="get">
<div class="grid">
<div><label>标的</label><select name="symbol"><option value="">选择标的</option>{sym_opts}</select></div>
<div><label>或 股票池</label><select name="universe">
<option value="">单股分析</option>
<option value="hs300"{" selected" if universe == "hs300" else ""}>沪深300</option>
<option value="zz500"{" selected" if universe == "zz500" else ""}>中证500</option>
</select></div>
<div><label>&nbsp;</label><button type="submit">分析</button></div>
</div></form></div>
{result_html}
<div class="card" style="color:#888;text-align:center;">
共 {len(symbols)} 只标的有因子数据
</div></body></html>"""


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
        rows += (
            f"<tr>"
            f"<td>{col}</td>"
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

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>{name} — {symbol}</title>
<style>{_SHARED_CSS}</style></head><body>
{_build_nav("/factor")}
<h1><a href='/factor'>{symbol}</a> — {name}</h1>
<div class="card" style="display:grid;grid-template-columns:repeat(4,1fr);gap:1rem;text-align:center">
<div><div style="font-size:1.5rem;color:{gc};font-weight:600">{ic.grade}</div><div style="color:#888">评级</div></div>
<div><div style="font-size:1.5rem">{ic.mean:+.4f}</div><div style="color:#888">IC均值</div></div>
<div><div style="font-size:1.5rem">{ic.ir:+.4f}</div><div style="color:#888">IR</div></div>
<div><div style="font-size:1.5rem">{ic.win_rate:.1%}</div><div style="color:#888">胜率</div></div>
</div>
<div class="card">
<h2>IC 时序</h2>
<canvas id="chart"></canvas>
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
