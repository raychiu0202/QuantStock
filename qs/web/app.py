"""FastAPI Web 应用 — 回测结果可视化。

极简界面，展示策略回测结果和对比。

启动方式：uv run python -m qs.web.app
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse

from qs.commons.types import Symbol
from qs.execution.evaluator import BacktestEvaluator
from qs.execution.runner import BacktestRunner
from qs.market.feed import ParquetDataFeed
from qs.market.types import Timeframe
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath

app = FastAPI(title="qs — A股量化回测系统")

_STRATEGIES = {
    "trend_breakout": "趋势突破",
    "bollinger_revert": "布林带均值回归",
    "combined": "双策略组合",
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


def _run_backtest(symbol: str, start: str, end: str, strategy_name: str) -> dict[str, Any]:
    """执行单次回测。"""
    from collections.abc import Callable

    from qs.strategy.base import Strategy
    from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy
    from qs.strategy.builtin.combined import CombinedStrategy
    from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

    strategy_map: dict[str, Callable[[], Strategy]] = {
        "trend_breakout": lambda: TrendBreakoutStrategy(
            breakout_period=15, volume_ratio_threshold=1.5, stop_period=10
        ),
        "bollinger_revert": BollingerRevertStrategy,
        "combined": CombinedStrategy,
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
            "pnl": round(
                (t.price * t.quantity - t.commission - t.stamp_duty) if t.side == "sell" else 0,
                2,
            ),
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


@app.get("/", response_class=HTMLResponse)
async def index():
    """主页。"""
    symbols = _get_available_symbols()
    return _render_page(symbols)


@app.get("/api/symbols")
async def api_symbols():
    """获取可用标的列表。"""
    return _get_available_symbols()


@app.get("/api/backtest")
async def api_backtest(
    symbol: str = Query(...),
    start: str = Query("2023-01-01"),
    end: str = Query("2025-12-31"),
    strategy: str = Query("bollinger_revert"),
):
    """执行回测并返回 JSON。"""
    return _run_backtest(symbol, start, end, strategy)


@app.get("/backtest", response_class=HTMLResponse)
async def backtest_page(
    symbol: str = Query(...),
    start: str = Query("2023-01-01"),
    end: str = Query("2025-12-31"),
    strategy: str = Query("bollinger_revert"),
):
    """回测结果页面。"""
    result = _run_backtest(symbol, start, end, strategy)
    symbols = _get_available_symbols()
    return _render_result_page(symbols, result)


@app.get("/api/live")
async def api_live(symbol: str = Query(...)):
    """获取实时行情。"""
    from qs.market.live_feed import LiveFeed

    feed = LiveFeed()
    try:
        quote = feed.get_quote(symbol)
        if quote is None:
            return {"error": f"无数据: {symbol}"}
        return {
            "symbol": quote.symbol,
            "open": quote.open,
            "high": quote.high,
            "low": quote.low,
            "close": quote.close,
            "volume": quote.volume,
            "amount": quote.amount,
            "timestamp": quote.timestamp,
        }
    finally:
        feed.close()


def _render_page(symbols: list[dict]) -> str:
    """渲染主页 HTML。"""
    symbol_options = "\n".join(
        f'<option value="{s["symbol"]}">{s["symbol"]}</option>' for s in symbols
    )
    strategy_options = "\n".join(
        f'<option value="{k}">{v}</option>' for k, v in _STRATEGIES.items()
    )
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>qs — A股量化回测系统</title>
<style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ font-family:-apple-system,BlinkMacSystemFont,sans-serif;
  background:#0a0a0a; color:#e0e0e0; padding:2rem; }}
h1 {{ color:#fff; font-size:1.5rem; margin-bottom:1.5rem; font-weight:300; }}
.card {{ background:#1a1a1a; border:1px solid #333; border-radius:8px;
  padding:1.5rem; margin-bottom:1rem; }}
label {{ display:block; margin-bottom:0.5rem; color:#888; font-size:0.85rem; }}
select,input {{ width:100%; padding:0.5rem; background:#252525; color:#fff;
  border:1px solid #444; border-radius:4px; font-size:0.95rem; }}
button {{ background:#2563eb; color:#fff; border:none; padding:0.7rem 2rem;
  border-radius:4px; cursor:pointer; font-size:1rem; width:100%; margin-top:1rem; }}
button:hover {{ background:#1d4ed8; }}
.grid {{ display:grid; grid-template-columns:1fr 1fr 1fr 1fr; gap:1rem; }}
a {{ color:#60a5fa; text-decoration:none; }}
</style>
</head>
<body>
<h1>qs — A股量化回测系统</h1>
<div class="card">
<form action="/backtest" method="get">
<div class="grid">
<div><label>标的</label><select name="symbol">{symbol_options}</select></div>
<div><label>起始日</label><input name="start" value="2023-01-01" type="date"></div>
<div><label>结束日</label><input name="end" value="2025-12-31" type="date"></div>
<div><label>策略</label><select name="strategy">{strategy_options}</select></div>
</div>
<button type="submit">运行回测</button>
</form>
</div>
<div class="card" style="color:#888; text-align:center;">
共 {len(symbols)} 只标的数据可用
</div>
</body></html>"""


def _render_result_page(symbols: list[dict], result: dict) -> str:
    """渲染回测结果页面。"""
    if "error" in result:
        return f"""<!DOCTYPE html><html><body style="background:#0a0a0a;color:#e0e0e0;
padding:2rem;font-family:sans-serif"><h2>错误: {result["error"]}</h2>
<a href="/" style="color:#60a5fa">返回</a></body></html>"""

    m = result["metrics"]
    symbol_options = "\n".join(
        f'<option value="{s["symbol"]}" '
        f"{'selected' if s['symbol'] == result['symbol'] else ''}>"
        f"{s['symbol']}</option>"
        for s in symbols
    )
    strategy_options = "\n".join(
        f'<option value="{k}" {"selected" if k == result["strategy"] else ""}>{v}</option>'
        for k, v in _STRATEGIES.items()
    )

    # 权益曲线数据
    equity_json = str(result["equity_curve"])

    _gc = {"A": "#22c55e", "B": "#eab308", "C": "#f97316", "D": "#ef4444"}
    grade_color = _gc.get(m["grade"], "#888")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{result["symbol"]} — {result["strategy_label"]}</title>
<style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ font-family:-apple-system,BlinkMacSystemFont,sans-serif;
  background:#0a0a0a; color:#e0e0e0; padding:2rem; }}
h1 {{ color:#fff; font-size:1.5rem; margin-bottom:1rem; font-weight:300; }}
.card {{ background:#1a1a1a; border:1px solid #333; border-radius:8px;
  padding:1.5rem; margin-bottom:1rem; }}
label {{ display:block; margin-bottom:0.5rem; color:#888; font-size:0.85rem; }}
select,input {{ width:100%; padding:0.5rem; background:#252525; color:#fff;
  border:1px solid #444; border-radius:4px; font-size:0.95rem; }}
button {{ background:#2563eb; color:#fff; border:none; padding:0.7rem 2rem;
  border-radius:4px; cursor:pointer; font-size:1rem; width:100%; margin-top:1rem; }}
button:hover {{ background:#1d4ed8; }}
.grid {{ display:grid; grid-template-columns:1fr 1fr 1fr 1fr; gap:1rem; }}
.metrics {{ display:grid; grid-template-columns:repeat(4,1fr); gap:1rem; }}
.metric {{ text-align:center; padding:1rem; background:#252525; border-radius:6px; }}
.metric .value {{ font-size:1.5rem; font-weight:600; color:#fff; }}
.metric .label {{ font-size:0.8rem; color:#888; margin-top:0.3rem; }}
canvas {{ width:100%; height:300px; }}
table {{ width:100%; border-collapse:collapse; }}
th,td {{ padding:0.5rem; text-align:left; border-bottom:1px solid #333; font-size:0.9rem; }}
th {{ color:#888; font-weight:400; }}
a {{ color:#60a5fa; text-decoration:none; }}
</style>
</head>
<body>
<h1><a href="/">{result["symbol"]}</a> — {result["strategy_label"]}</h1>

<div class="card">
<form action="/backtest" method="get">
<div class="grid">
<div><label>标的</label><select name="symbol">{symbol_options}</select></div>
<div><label>起始日</label><input name="start" value="{result["start"]}" type="date"></div>
<div><label>结束日</label><input name="end" value="{result["end"]}" type="date"></div>
<div><label>策略</label><select name="strategy">{strategy_options}</select></div>
</div>
<button type="submit">运行回测</button>
</form>
</div>

<div class="card metrics">
<div class="metric"><div class="value" style="color:{grade_color}">{{m["grade"]}}</div>
<div class="label">评级</div></div>
<div class="metric"><div class="value">{{m["total_return"]:>+7.2f}}%</div>
<div class="label">总收益</div></div>
<div class="metric"><div class="value">{{m["max_drawdown"]:>6.2f}}%</div>
<div class="label">最大回撤</div></div>
<div class="metric"><div class="value">{{m["win_rate"]:>5.1f}}%</div>
<div class="label">胜率</div></div>
</div>

<div class="card metrics">
<div class="metric"><div class="value">{{m["annual_return"]:>+7.2f}}%</div>
<div class="label">年化收益</div></div>
<div class="metric"><div class="value">{{m["sharpe_ratio"]:>6.2f}}</div>
<div class="label">夏普比率</div></div>
<div class="metric"><div class="value">{{m["num_trades"]}}</div>
<div class="label">交易次数</div></div>
<div class="metric"><div class="value">{{result["bars"]}}</div>
<div class="label">K线数</div></div>
</div>

<div class="card">
<h3 style="margin-bottom:0.5rem;font-weight:400;">权益曲线</h3>
<canvas id="chart"></canvas>
</div>

<div class="card">
<h3 style="margin-bottom:0.5rem;font-weight:400;">交易记录（共 {len(result["trades"])} 笔）</h3>
<table>
<tr><th>日期</th><th>方向</th><th>价格</th><th>数量</th></tr>
{
        " ".join(
            f"<tr><td>{t['date']}</td>"
            f"<td>{'买' if t['side'] == 'buy' else '卖'}</td>"
            f"<td>{t['price']}</td><td>{t['quantity']}</td></tr>"
            for t in result["trades"]
        )
    }
</table>
</div>

<p style="color:#888;margin-top:1rem;">{m["summary"]}</p>

<script>
const data = {equity_json};
const canvas = document.getElementById("chart");
const ctx = canvas.getContext("2d");
canvas.width = canvas.offsetWidth * 2;
canvas.height = 600;
const w = canvas.width, h = canvas.height;
const pad = 80;
const vals = data.map(d => d.equity);
const mn = Math.min(...vals), mx = Math.max(...vals);
const rng = mx - mn || 1;
ctx.strokeStyle = "#333"; ctx.lineWidth = 1;
ctx.beginPath();
ctx.moveTo(pad, pad); ctx.lineTo(pad, h-pad); ctx.lineTo(w-pad, h-pad);
ctx.stroke();
ctx.strokeStyle = "#2563eb"; ctx.lineWidth = 3;
ctx.beginPath();
data.forEach((d, i) => {{
  const x = pad + (i / (data.length-1)) * (w - 2*pad);
  const y = h - pad - ((d.equity - mn) / rng) * (h - 2*pad);
  i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
}});
ctx.stroke();
ctx.fillStyle = "#888"; ctx.font = "24px sans-serif";
ctx.fillText(mx.toFixed(0), 10, pad+20);
ctx.fillText(mn.toFixed(0), 10, h-pad);
data.forEach((d, i) => {{
  if (i % Math.ceil(data.length/6) === 0) {{
    const x = pad + (i/(data.length-1)) * (w-2*pad);
    ctx.fillText(d.date, x-40, h-pad+30);
  }}
}});
</script>
</body></html>"""
