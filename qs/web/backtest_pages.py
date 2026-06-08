"""回测结果页面——单股回测 + 权益曲线 + 交易记录。

路由: /backtest, /api/backtest, /api/symbols

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from qs.commons.types import Symbol
from qs.execution.evaluator import BacktestEvaluator
from qs.execution.runner import BacktestRunner
from qs.market.feed import ParquetDataFeed
from qs.market.types import Timeframe
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath
from qs.strategy.base import Strategy
from qs.web.nav import _SEARCH_SELECT_JS, _SHARED_CSS, _build_nav, _build_search_select

router = APIRouter(tags=["backtest"])

_STRATEGIES = {
    "trend_breakout": "趋势突破",
    "bollinger_revert": "布林带均值回归",
    "combined": "双策略组合",
    "momentum": "动量策略",
    "ma_cross": "均线交叉",
}

# 每个策略的可调参数：{参数名: (中文标签, 默认值, 类型)}
_STRATEGY_PARAMS: dict[str, dict[str, tuple[str, float | int, str]]] = {
    "trend_breakout": {
        "breakout_period": ("突破周期", 20, "int"),
        "volume_ratio_threshold": ("量比阈值", 1.5, "float"),
        "trailing_stop_pct": ("移动止盈%", 5.0, "float"),
    },
    "bollinger_revert": {
        "bb_period": ("布林周期", 20, "int"),
        "rsi_oversold": ("RSI超卖线", 30.0, "float"),
        "trailing_stop_pct": ("移动止盈%", 5.0, "float"),
    },
    "combined": {
        "tb_breakout_period": ("突破周期", 15, "int"),
        "br_rsi_oversold": ("RSI超卖线", 30.0, "float"),
    },
    "momentum": {
        "roc_period": ("动量周期", 12, "int"),
        "roc_threshold": ("动量阈值%", 5.0, "float"),
        "trailing_stop_pct": ("移动止盈%", 5.0, "float"),
    },
    "ma_cross": {
        "fast_period": ("快线天数", 5, "int"),
        "slow_period": ("慢线天数", 20, "int"),
    },
}


def _get_available_symbols() -> list[dict[str, str]]:
    """获取所有有数据的标的。"""
    paths = StoragePath()
    symbols = []
    for p in sorted(paths.raw_dir.glob("*_day.parquet")):
        sym = p.name.split("_")[0]
        if not sym.startswith("510"):
            symbols.append({"symbol": sym, "file": str(p)})
    return symbols


def _run_backtest(
    symbol: str, start: str, end: str, strategy_name: str, params: dict[str, Any] | None = None
) -> dict[str, Any]:
    """执行单次回测。"""
    from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy
    from qs.strategy.builtin.combined import CombinedStrategy
    from qs.strategy.builtin.ma_cross import MACrossStrategy
    from qs.strategy.builtin.momentum import MomentumStrategy
    from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

    p = params or {}

    # 百分比参数：用户输入 5 表示 5%，需转为 0.05
    _pct_keys = {"trailing_stop_pct", "roc_threshold"}
    p = {k: (v / 100 if k in _pct_keys and v > 1 else v) for k, v in p.items()}

    strategy_map: dict[str, Callable[[], Strategy]] = {
        "trend_breakout": lambda: TrendBreakoutStrategy(
            breakout_period=p.get("breakout_period", 20),
            volume_ratio_threshold=p.get("volume_ratio_threshold", 1.5),
            trailing_stop_pct=p.get("trailing_stop_pct", 0.05),
        ),
        "bollinger_revert": lambda: BollingerRevertStrategy(
            bb_period=p.get("bb_period", 20),
            rsi_oversold=p.get("rsi_oversold", 30.0),
            trailing_stop_pct=p.get("trailing_stop_pct", 0.05),
        ),
        "combined": lambda: CombinedStrategy(
            tb_breakout_period=p.get("tb_breakout_period", 15),
            br_rsi_oversold=p.get("br_rsi_oversold", 30.0),
        ),
        "momentum": lambda: MomentumStrategy(
            roc_period=p.get("roc_period", 12),
            roc_threshold=p.get("roc_threshold", 0.05),
            trailing_stop_pct=p.get("trailing_stop_pct", 0.05),
        ),
        "ma_cross": lambda: MACrossStrategy(
            fast_period=p.get("fast_period", 5),
            slow_period=p.get("slow_period", 20),
        ),
    }

    if strategy_name not in strategy_map:
        return {"error": f"未知策略: {strategy_name}"}

    paths = StoragePath()
    store = ParquetStore()
    sym = Symbol(symbol)
    data_path = paths.raw_parquet(sym, "day")

    if not data_path.exists():
        return {"error": f"无数据: {symbol}"}

    feed = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)
    bars = list(feed)
    if not bars:
        return {"error": "数据为空"}

    feed = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)
    strat = strategy_map[strategy_name]()
    runner = BacktestRunner(symbol, start, end).strategy(strat).cash(100000.0)
    result = runner.run(feed)

    evaluator = BacktestEvaluator()
    report = evaluator.evaluate(result)

    # 权益曲线（采样最多 200 个点）
    curve = result.portfolio.equity_curve
    step = max(1, len(curve) // 200)
    equity_data = [
        {
            "date": str(curve[i].timestamp)[:10],
            "equity": round(curve[i].total_equity, 2),
        }
        for i in range(0, len(curve), step)
    ]

    # 交易列表
    trades = [
        {
            "date": str(t.timestamp)[:10],
            "side": t.side,
            "price": round(t.price, 2),
            "quantity": t.quantity,
        }
        for t in result.portfolio.trades
    ]

    return {
        "symbol": symbol,
        "strategy": strategy_name,
        "strategy_label": _STRATEGIES.get(strategy_name, strategy_name),
        "start": start,
        "end": end,
        "bars": result.bars_processed,
        "metrics": {
            "total_return": report.total_return,
            "annual_return": report.annual_return,
            "max_drawdown": report.max_drawdown,
            "sharpe_ratio": report.sharpe_ratio,
            "win_rate": report.win_rate,
            "num_trades": report.num_trades,
            "grade": report.grade,
            "summary": report.summary,
        },
        "equity_curve": equity_data,
        "trades": trades,
    }


def _build_form(
    symbols: list[dict],
    symbol: str = "",
    start: str = "2023-01-01",
    end: str = "2025-12-31",
    strategy: str = "bollinger_revert",
    params: dict[str, Any] | None = None,
) -> str:
    """构建表单 HTML（含策略参数）。"""
    sym_opts = [(s["symbol"], s["symbol"]) for s in symbols]
    sym_select = _build_search_select("symbol", sym_opts, symbol)

    strat_opts = []
    for k, v in _STRATEGIES.items():
        sel = " selected" if k == strategy else ""
        strat_opts.append(f'<option value="{k}"{sel}>{v}</option>')

    # 策略参数区域（JS 按策略切换显示）
    p = params or {}
    param_sections: list[str] = []
    for strat_key, param_defs in _STRATEGY_PARAMS.items():
        fields_html = ""
        for param_name, (label, default, _ptype) in param_defs.items():
            val = p.get(param_name, default)
            fields_html += (
                f"<div><label>{label}</label>"
                f'<input type="number" name="p_{param_name}" value="{val}" '
                f'step="{"0.1" if isinstance(default, float) else "1"}"></div>'
            )
        param_sections.append(
            f'<div class="strat-params" id="params-{strat_key}" '
            f'style="display:{"grid" if strat_key == strategy else "none"}">'
            f"{fields_html}</div>"
        )

    param_divs = "\n".join(param_sections)

    return f"""
<div class="card">
<form action="/backtest" method="get">
<div class="grid">
<div><label>标的</label>{sym_select}</div>
<div><label>起始日</label><input name="start" value="{start}" type="date"></div>
<div><label>结束日</label><input name="end" value="{end}" type="date"></div>
<div><label>策略</label><select name="strategy" id="strat-select"
  onchange="showParams(this.value)">{"".join(strat_opts)}</select></div>
</div>
<div id="params-area" style="margin-top:0.8rem">{param_divs}</div>
<button type="submit" style="margin-top:0.8rem">运行回测</button>
</form>
</div>
<style>.strat-params {{ display:grid; grid-template-columns:1fr 1fr 1fr; gap:0.8rem; }}</style>
<script>
function showParams(s) {{
  document.querySelectorAll('.strat-params').forEach(function(el) {{
    el.style.display = el.id === 'params-' + s ? 'grid' : 'none';
  }});
}}
</script>"""


def _build_chart_js(equity_data: list[dict]) -> str:
    """构建权益曲线 Canvas 绘图 JS。"""
    return (
        """
<script>
const data = """
        + str(equity_data)
        + """;
const canvas = document.getElementById("chart");
if (!canvas || !data.length) { console.log("no chart data"); } else {
const ctx = canvas.getContext("2d");
canvas.width = canvas.offsetWidth * 2;
canvas.height = 600;
const w = canvas.width, h = canvas.height, pad = 80;
const vals = data.map(d => d.equity);
const mn = Math.min(...vals), mx = Math.max(...vals);
const rng = mx - mn || 1;
ctx.strokeStyle = "#333"; ctx.lineWidth = 1;
ctx.beginPath();
ctx.moveTo(pad, pad); ctx.lineTo(pad, h-pad); ctx.lineTo(w-pad, h-pad);
ctx.stroke();
ctx.strokeStyle = "#2563eb"; ctx.lineWidth = 3;
ctx.beginPath();
data.forEach((d, i) => {
  const x = pad + (i / (data.length-1)) * (w - 2*pad);
  const y = h - pad - ((d.equity - mn) / rng) * (h - 2*pad);
  i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
});
ctx.stroke();
ctx.fillStyle = "#888"; ctx.font = "24px sans-serif";
ctx.fillText(mx.toFixed(0), 10, pad+20);
ctx.fillText(mn.toFixed(0), 10, h-pad);
data.forEach((d, i) => {
  if (i % Math.ceil(data.length/6) === 0) {
    const x = pad + (i/(data.length-1)) * (w-2*pad);
    ctx.fillText(d.date, x-40, h-pad+30);
  }
});
}
</script>"""
    )


def _metric_card(value: str, label: str, color: str = "") -> str:
    """构建单个指标卡片。"""
    style = f' style="color:{color}"' if color else ""
    return (
        f'<div class="metric"><div class="value"{style}>'
        f'{value}</div><div class="label">{label}</div></div>'
    )


@router.get("/api/symbols")
async def api_symbols():
    """获取可用标的列表。"""
    return _get_available_symbols()


def _extract_params(strategy_name: str, qp: dict[str, str]) -> dict[str, Any]:
    """从查询参数中提取策略参数（p_ 前缀）。"""
    param_defs = _STRATEGY_PARAMS.get(strategy_name, {})
    result: dict[str, Any] = {}
    for param_name, (_label, _default, ptype) in param_defs.items():
        raw = qp.get(f"p_{param_name}")
        if raw is not None:
            with contextlib.suppress(ValueError, TypeError):
                result[param_name] = int(raw) if ptype == "int" else float(raw)
    return result


@router.get("/api/backtest")
async def api_backtest(request: Request):
    """执行回测并返回 JSON。"""
    qp = dict(request.query_params)
    symbol = qp.get("symbol", "")
    start = qp.get("start", "2023-01-01")
    end = qp.get("end", "2025-12-31")
    strategy = qp.get("strategy", "bollinger_revert")
    params = _extract_params(strategy, qp)
    return _run_backtest(symbol, start, end, strategy, params)


@router.get("/backtest", response_class=HTMLResponse)
async def backtest_page(request: Request):
    """回测结果页面。"""
    qp = dict(request.query_params)
    symbol = qp.get("symbol", "")
    start = qp.get("start", "2023-01-01")
    end = qp.get("end", "2025-12-31")
    strategy = qp.get("strategy", "bollinger_revert")
    params = _extract_params(strategy, qp)

    try:
        result = _run_backtest(symbol, start, end, strategy, params)
    except Exception as e:
        result = {"error": str(e)}
    symbols = _get_available_symbols()

    if "error" in result:
        return f"""<!DOCTYPE html><html><head><style>{_SHARED_CSS}</style></head>
<body><h2>错误: {result["error"]}</h2>
<a href="/">返回</a></body></html>"""

    m = result["metrics"]
    form = _build_form(symbols, symbol, start, end, strategy, params)

    grade_colors = {"A": "#22c55e", "B": "#eab308", "C": "#f97316", "D": "#ef4444"}
    gc = grade_colors.get(m["grade"], "#888")
    ret_color = "#22c55e" if m["total_return"] > 0 else "#ef4444"

    row1 = (
        _metric_card(m["grade"], "评级", gc)
        + _metric_card(f"{m['total_return']:+.2f}%", "总收益", ret_color)
        + _metric_card(f"{m['max_drawdown']:.2f}%", "最大回撤")
        + _metric_card(f"{m['win_rate']:.1f}%", "胜率")
    )
    row2 = (
        _metric_card(f"{m['annual_return']:+.2f}%", "年化收益", ret_color)
        + _metric_card(f"{m['sharpe_ratio']:.2f}", "夏普比率")
        + _metric_card(str(m["num_trades"]), "交易次数")
        + _metric_card(str(result["bars"]), "K线数")
    )

    # 交易表格
    trade_rows = ""
    for t in result["trades"]:
        side_text = "买" if t["side"] == "buy" else "卖"
        trade_rows += (
            f"<tr><td>{t['date']}</td><td>{side_text}</td>"
            f"<td>{t['price']}</td><td>{t['quantity']}</td></tr>"
        )

    chart_js = _build_chart_js(result["equity_curve"])

    # 指标说明
    result_guide = (
        '<div class="page-help">'
        "<h4>结果怎么看</h4>"
        "<ul>"
        f"<li><b>评级 {m['grade']}</b>：综合评分。A/B 说明策略有效可考虑用，C/D 说明不适合这只股票</li>"
        f"<li><b>总收益 {m['total_return']:+.2f}%</b>：从回测开始到结束，虚拟账户赚了还是亏了</li>"
        f"<li><b>最大回撤 {m['max_drawdown']:.2f}%</b>：最惨的时候亏了多少。{'< 20% 风险可控' if m['max_drawdown'] < 20 else '> 20%，风险较大，做好心理准备'}</li>"
        f"<li><b>夏普比率 {m['sharpe_ratio']:.2f}</b>：每承担一份风险换来多少收益。> 1 不错，> 2 很好</li>"
        f"<li><b>胜率 {m['win_rate']:.1f}%</b>：赚钱的交易占总交易的比例</li>"
        f"<li><b>交易次数 {m['num_trades']}</b>：{'频繁交易，手续费会吃掉部分利润' if m['num_trades'] > 200 else '交易频率适中'}</li>"
        "<li><b>权益曲线</b>：账户金额随时间的变化。稳步上升好，大起大落不好</li>"
        "</ul>"
        "</div>"
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{symbol} — {result["strategy_label"]}</title>
<style>{_SHARED_CSS}</style></head><body>
{_build_nav("/backtest")}
{form}
<div class="card metrics">{row1}</div>
<div class="card metrics">{row2}</div>
{result_guide}
<div class="card">
<h3 style="margin-bottom:0.5rem;font-weight:400;">权益曲线（账户金额随时间的变化）</h3>
<canvas id="chart"></canvas>
</div>
<div class="card">
<h3 style="margin-bottom:0.5rem;font-weight:400;">交易记录（共 {len(result["trades"])} 笔）</h3>
<table><tr><th>日期</th><th>方向</th><th>价格</th><th>数量</th></tr>
<tbody id="trade-table" data-paginate="20">{trade_rows}</tbody></table>
</div>
<p style="color:#888;margin-top:1rem;">{m["summary"]}</p>
<div class="next-step">
<span class="arrow">\u2192</span>
下一步：<a href="/factor?symbol={symbol}">查看因子分析</a>，
看哪些因子对收益有预测力
</div>
{chart_js}
{_SEARCH_SELECT_JS}
</body></html>"""
