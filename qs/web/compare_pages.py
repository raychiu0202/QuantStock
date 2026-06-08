"""策略对比页面——多策略指标对比 + 权益曲线叠加。

路由: /compare

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse

from qs.web.backtest_pages import (
    _STRATEGIES,
    _get_available_symbols,
    _run_backtest,
)
from qs.web.nav import _SEARCH_SELECT_JS, _SHARED_CSS, _build_nav, _build_search_select

router = APIRouter(tags=["compare"])


def _build_multi_chart_js(curves: dict[str, list[dict]], colors: dict[str, str]) -> str:
    """构建多曲线权益对比 JS。"""
    datasets = []
    for name, data in curves.items():
        color = colors.get(name, "#fff")
        datasets.append(
            "{label:'" + _STRATEGIES.get(name, name) + "',"
            "data:" + str(data) + ","
            "color:'" + color + "'}"
        )
    return (
        """
<script>
const datasets = ["""
        + ",".join(datasets)
        + """];
const canvas = document.getElementById("chart");
if (canvas && datasets.length) {
const ctx = canvas.getContext("2d");
canvas.width = canvas.offsetWidth * 2;
canvas.height = 600;
const w = canvas.width, h = canvas.height, pad = 80;
let allVals = [];
datasets.forEach(ds => ds.data.forEach(d => allVals.push(d.equity)));
const mn = Math.min(...allVals), mx = Math.max(...allVals);
const rng = mx - mn || 1;
ctx.strokeStyle = "#333"; ctx.lineWidth = 1;
ctx.beginPath();
ctx.moveTo(pad, pad); ctx.lineTo(pad, h-pad); ctx.lineTo(w-pad, h-pad);
ctx.stroke();
datasets.forEach(ds => {
  ctx.strokeStyle = ds.color; ctx.lineWidth = 2; ctx.beginPath();
  ds.data.forEach((d, i) => {
    const x = pad + (i / (ds.data.length-1)) * (w - 2*pad);
    const y = h - pad - ((d.equity - mn) / rng) * (h - 2*pad);
    i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  });
  ctx.stroke();
});
ctx.fillStyle = "#888"; ctx.font = "24px sans-serif";
ctx.fillText(mx.toFixed(0), 10, pad+20);
ctx.fillText(mn.toFixed(0), 10, h-pad);
// 图例
let ly = pad + 10;
datasets.forEach(ds => {
  ctx.fillStyle = ds.color;
  ctx.fillRect(w-pad+10, ly, 20, 14);
  ctx.fillStyle = "#888";
  ctx.fillText(ds.label, w-pad+36, ly+12);
  ly += 24;
});
}
</script>"""
    )


@router.get("/compare", response_class=HTMLResponse)
async def compare_page(
    symbol: str = Query("600549"),
    start: str = Query("2023-01-01"),
    end: str = Query("2025-12-31"),
):
    """多策略对比页面。"""
    strategies = ["trend_breakout", "bollinger_revert", "combined"]
    results = {}
    for s in strategies:
        r = _run_backtest(symbol, start, end, s)
        if "error" not in r:
            results[s] = r

    if not results:
        return f"""<!DOCTYPE html><html><head><style>{_SHARED_CSS}</style></head>
<body><h2>无数据: {symbol}</h2><a href="/">返回</a></body></html>"""

    # 构建对比表格
    header = "<tr><th>指标</th>"
    for s in strategies:
        label = _STRATEGIES.get(s, s)
        header += f"<th>{label}</th>"
    header += "</tr>"

    metric_keys = [
        ("评级", "grade"),
        ("总收益", "total_return"),
        ("年化收益", "annual_return"),
        ("最大回撤", "max_drawdown"),
        ("夏普比率", "sharpe_ratio"),
        ("胜率", "win_rate"),
        ("交易次数", "num_trades"),
    ]
    rows = ""
    for label, key in metric_keys:
        row = f"<tr><td>{label}</td>"
        for s in strategies:
            if s in results:
                val = results[s]["metrics"][key]
                if isinstance(val, float):
                    if key in ("win_rate",):
                        cell = f"{val:.1f}%"
                    elif key in ("sharpe_ratio",):
                        cell = f"{val:.2f}"
                    elif key in ("total_return", "annual_return"):
                        color = "#22c55e" if val > 0 else "#ef4444"
                        cell = f'<span style="color:{color}">{val:+.2f}%</span>'
                    elif key == "max_drawdown":
                        cell = f"{val:.2f}%"
                    else:
                        cell = str(val)
                else:
                    color = {"A": "#22c55e", "B": "#eab308", "C": "#f97316", "D": "#ef4444"}.get(
                        str(val), "#fff"
                    )
                    cell = f'<span style="color:{color}">{val}</span>'
                row += f"<td>{cell}</td>"
            else:
                row += "<td>-</td>"
        row += "</tr>"
        rows += row

    # 权益曲线对比 JS
    curves = {s: results[s]["equity_curve"] for s in results}
    colors = {"trend_breakout": "#f97316", "bollinger_revert": "#2563eb", "combined": "#22c55e"}
    chart_js = _build_multi_chart_js(curves, colors)

    symbols = _get_available_symbols()
    sym_opts = [(s["symbol"], s["symbol"]) for s in symbols]
    sym_select = _build_search_select("symbol", sym_opts, symbol)

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{symbol} — 策略对比</title>
<style>{_SHARED_CSS}</style></head><body>
{_build_nav("/compare")}
<div class="card">
<form action="/compare" method="get">
<div class="grid">
<div><label>标的</label>{sym_select}</div>
<div><label>起始日</label><input name="start" value="{start}" type="date"></div>
<div><label>结束日</label><input name="end" value="{end}" type="date"></div>
<div><label>&nbsp;</label><button type="submit">对比</button></div>
</div></form></div>
<div class="card">
<h3 style="margin-bottom:0.5rem;font-weight:400;">指标对比</h3>
<table>{header}{rows}</table>
</div>
<div class="card">
<h3 style="margin-bottom:0.5rem;font-weight:400;">权益曲线对比</h3>
<canvas id="chart"></canvas>
</div>
{chart_js}
<p style="color:#888;margin-top:1rem;">{results[list(results.keys())[0]]["metrics"]["summary"]}</p>
{_SEARCH_SELECT_JS}
</body></html>"""
