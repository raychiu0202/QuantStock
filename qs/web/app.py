"""FastAPI Web 应用 — 回测结果可视化 + 模拟盘信号推送。

极简界面，展示策略回测结果、对比和实时信号。

启动方式：uv run python -m qs.web.app
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

from qs.commons.types import Symbol
from qs.execution.evaluator import BacktestEvaluator
from qs.execution.runner import BacktestRunner
from qs.market.feed import ParquetDataFeed
from qs.market.types import Timeframe
from qs.simulation.paper_engine import PaperEngine
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath
from qs.strategy.base import Strategy
from qs.web.dashboard import router as _dashboard_router
from qs.web.factor_pages import router as _factor_router
from qs.web.ml_pages import router as _ml_router

app = FastAPI(title="qs — A股量化回测系统")
app.include_router(_dashboard_router)
app.include_router(_factor_router)
app.include_router(_ml_router)

# WebSocket 连接管理
_ws_clients: list[WebSocket] = []

# 最近信号缓存
_recent_signals: list[dict] = []

_STRATEGIES = {
    "trend_breakout": "趋势突破",
    "bollinger_revert": "布林带均值回归",
    "combined": "双策略组合",
    "momentum": "动量策略",
}

_CSS = """
* { margin:0; padding:0; box-sizing:border-box; }
body { font-family:-apple-system,BlinkMacSystemFont,sans-serif;
  background:#0a0a0a; color:#e0e0e0; padding:2rem; }
h1 { color:#fff; font-size:1.5rem; margin-bottom:1.5rem; font-weight:300; }
h2 { color:#fff; font-size:1.2rem; margin-bottom:1rem; font-weight:400; }
.card { background:#1a1a1a; border:1px solid #333; border-radius:8px;
  padding:1.5rem; margin-bottom:1rem; }
label { display:block; margin-bottom:0.5rem; color:#888; font-size:0.85rem; }
select,input { width:100%; padding:0.5rem; background:#252525; color:#fff;
  border:1px solid #444; border-radius:4px; font-size:0.95rem; }
button { background:#2563eb; color:#fff; border:none; padding:0.7rem 2rem;
  border-radius:4px; cursor:pointer; font-size:1rem; width:100%; margin-top:1rem; }
button:hover { background:#1d4ed8; }
.grid { display:grid; grid-template-columns:1fr 1fr 1fr 1fr; gap:1rem; }
.metrics { display:grid; grid-template-columns:repeat(4,1fr); gap:1rem; }
.metric { text-align:center; padding:1rem; background:#252525; border-radius:6px; }
.metric .value { font-size:1.5rem; font-weight:600; color:#fff; }
.metric .label { font-size:0.8rem; color:#888; margin-top:0.3rem; }
canvas { width:100%; height:300px; }
table { width:100%; border-collapse:collapse; }
th,td { padding:0.5rem; text-align:left; border-bottom:1px solid #333; font-size:0.9rem; }
th { color:#888; font-weight:400; }
a { color:#60a5fa; text-decoration:none; }
.positive { color:#22c55e; }
.negative { color:#ef4444; }
"""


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
    from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy
    from qs.strategy.builtin.combined import CombinedStrategy
    from qs.strategy.builtin.momentum import MomentumStrategy
    from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

    strategy_map: dict[str, Callable[[], Strategy]] = {
        "trend_breakout": lambda: TrendBreakoutStrategy(
            breakout_period=15, volume_ratio_threshold=1.5, stop_period=10
        ),
        "bollinger_revert": BollingerRevertStrategy,
        "combined": CombinedStrategy,
        "momentum": MomentumStrategy,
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
) -> str:
    """构建表单 HTML。"""
    opts = []
    for s in symbols:
        sel = " selected" if s["symbol"] == symbol else ""
        opts.append(f'<option value="{s["symbol"]}"{sel}>{s["symbol"]}</option>')

    strat_opts = []
    for k, v in _STRATEGIES.items():
        sel = " selected" if k == strategy else ""
        strat_opts.append(f'<option value="{k}"{sel}>{v}</option>')

    return f"""
<div class="card">
<form action="/backtest" method="get">
<div class="grid">
<div><label>标的</label><select name="symbol">{"".join(opts)}</select></div>
<div><label>起始日</label><input name="start" value="{start}" type="date"></div>
<div><label>结束日</label><input name="end" value="{end}" type="date"></div>
<div><label>策略</label><select name="strategy">{"".join(strat_opts)}</select></div>
</div>
<button type="submit">运行回测</button>
</form>
</div>"""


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


@app.get("/", response_class=HTMLResponse)
async def index():
    """主页。"""
    symbols = _get_available_symbols()
    form = _build_form(symbols)
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>qs — A股量化回测系统</title>
<style>{_CSS}</style></head><body>
<h1>qs — A股量化回测系统</h1>
{form}
<div class="card" style="color:#888;text-align:center;">
共 {len(symbols)} 只标的数据可用
</div></body></html>"""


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

    if "error" in result:
        return f"""<!DOCTYPE html><html><head><style>{_CSS}</style></head>
<body><h2>错误: {result["error"]}</h2>
<a href="/">返回</a></body></html>"""

    m = result["metrics"]
    form = _build_form(symbols, symbol, start, end, strategy)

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

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>{symbol} — {result["strategy_label"]}</title>
<style>{_CSS}</style></head><body>
<h1><a href="/">{symbol}</a> — {result["strategy_label"]}</h1>
{form}
<div class="card metrics">{row1}</div>
<div class="card metrics">{row2}</div>
<div class="card">
<h3 style="margin-bottom:0.5rem;font-weight:400;">权益曲线</h3>
<canvas id="chart"></canvas>
</div>
<div class="card">
<h3 style="margin-bottom:0.5rem;font-weight:400;">交易记录（共 {len(result["trades"])} 笔）</h3>
<table><tr><th>日期</th><th>方向</th><th>价格</th><th>数量</th></tr>
{trade_rows}</table>
</div>
<p style="color:#888;margin-top:1rem;">{m["summary"]}</p>
{chart_js}
</body></html>"""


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


@app.get("/compare", response_class=HTMLResponse)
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
        return f"""<!DOCTYPE html><html><head><style>{_CSS}</style></head>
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
    symbol_options = "\n".join(
        f'<option value="{s["symbol"]}"'
        f"{' selected' if s['symbol'] == symbol else ''}>"
        f"{s['symbol']}</option>"
        for s in symbols
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>{symbol} — 策略对比</title>
<style>{_CSS}</style></head><body>
<h1><a href="/">{symbol}</a> — 策略对比</h1>
<div class="card">
<form action="/compare" method="get">
<div class="grid">
<div><label>标的</label><select name="symbol">{symbol_options}</select></div>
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
</body></html>"""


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


@app.get("/live", response_class=HTMLResponse)
async def live_page(
    symbols_query: str = Query("600549,000858,002558", alias="symbols"),
):
    """实时行情页面。"""
    from qs.market.live_feed import LiveFeed

    sym_list = [s.strip() for s in symbols_query.split(",") if s.strip()]
    feed = LiveFeed()
    quotes = []
    try:
        quotes = feed.get_quotes(sym_list)
    finally:
        feed.close()

    rows = ""
    for q in quotes:
        chg = ((q.close - q.open) / q.open * 100) if q.open > 0 else 0
        chg_color = "#22c55e" if chg >= 0 else "#ef4444"
        rows += (
            f"<tr>"
            f"<td><a href='/backtest?symbol={q.symbol}'>{q.symbol}</a></td>"
            f"<td>{q.open:.2f}</td>"
            f"<td>{q.high:.2f}</td>"
            f"<td>{q.low:.2f}</td>"
            f"<td style='color:{chg_color}'>{q.close:.2f}</td>"
            f"<td style='color:{chg_color}'>{chg:+.2f}%</td>"
            f"<td>{q.volume / 10000:.0f}万</td>"
            f"<td>{q.timestamp}</td>"
            f"</tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>实时行情</title>
<style>{_CSS}</style></head><body>
<h1><a href="/">实时行情</a></h1>
<div class="card">
<form action="/live" method="get">
<label>标的（逗号分隔）</label>
<div style="display:flex;gap:1rem">
<input name="symbols" value="{symbols_query}" style="flex:1">
<button type="submit" style="width:auto;margin:0;padding:0.5rem 1.5rem">刷新</button>
</div></form></div>
<div class="card">
<table>
<tr><th>标的</th><th>开盘</th><th>最高</th><th>最低</th><th>收盘</th><th>涨跌</th><th>成交量</th><th>日期</th></tr>
{rows}
</table></div>
</body></html>"""


@app.websocket("/ws/signals")
async def ws_signals(websocket: WebSocket) -> None:
    """WebSocket 信号推送。"""
    await websocket.accept()
    _ws_clients.append(websocket)
    # 先发送缓存的历史信号
    for sig in _recent_signals:
        await websocket.send_json(sig)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        _ws_clients.remove(websocket)


async def _broadcast_signal(signal_dict: dict) -> None:
    """广播信号到所有 WebSocket 客户端。"""
    for ws in _ws_clients:
        try:
            await ws.send_json(signal_dict)
        except Exception:
            _ws_clients.remove(ws)


@app.get("/api/scan")
async def api_scan(
    strategy: str = Query("combined"),
    start: str = Query("2023-01-01"),
    end: str = Query("2025-12-31"),
):
    """扫描所有标的，返回最新信号。"""
    from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy
    from qs.strategy.builtin.combined import CombinedStrategy
    from qs.strategy.builtin.momentum import MomentumStrategy
    from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

    strategy_map: dict[str, Callable[[], Strategy]] = {
        "trend_breakout": lambda: TrendBreakoutStrategy(
            breakout_period=15, volume_ratio_threshold=1.5, stop_period=10
        ),
        "bollinger_revert": BollingerRevertStrategy,
        "combined": CombinedStrategy,
        "momentum": MomentumStrategy,
    }

    if strategy not in strategy_map:
        return {"error": f"未知策略: {strategy}"}

    symbols = [s["symbol"] for s in _get_available_symbols()]
    engine = PaperEngine(strategy_map[strategy], _STRATEGIES.get(strategy, strategy))

    # 异步执行扫描（避免阻塞事件循环）
    loop = asyncio.get_event_loop()
    signals = await loop.run_in_executor(None, lambda: engine.scan_all(symbols, start, end))

    # 转为 dict 并广播
    result = []
    for sig in signals:
        d = {
            "symbol": sig.symbol,
            "strategy": sig.strategy,
            "direction": sig.direction,
            "quantity": sig.quantity,
            "reason": sig.reason,
            "price": sig.price,
            "timestamp": str(sig.timestamp)[:19],
            "scanned_at": str(sig.scanned_at)[:19],
        }
        result.append(d)
        _recent_signals.append(d)
        await _broadcast_signal(d)

    # 限制缓存大小
    while len(_recent_signals) > 200:
        _recent_signals.pop(0)

    return {"count": len(result), "signals": result}


@app.get("/simulation", response_class=HTMLResponse)
async def simulation_page(
    strategy: str = Query("combined"),
    start: str = Query("2023-01-01"),
    end: str = Query("2025-12-31"),
):
    """模拟盘信号页面。"""
    strat_opts = "".join(
        f'<option value="{k}"{" selected" if k == strategy else ""}>{v}</option>'
        for k, v in _STRATEGIES.items()
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>模拟盘信号</title>
<style>{_CSS}</style>
<script>
let ws = null;
function connect() {{
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  ws = new WebSocket(proto + '://' + location.host + '/ws/signals');
  ws.onmessage = function(e) {{
    const sig = JSON.parse(e.data);
    addSignalRow(sig);
  }};
  ws.onclose = function() {{ setTimeout(connect, 3000); }};
}}
function addSignalRow(sig) {{
  const tbody = document.getElementById('signals');
  const dir_color = sig.direction === 'buy' ? '#22c55e' : '#ef4444';
  const dir_text = sig.direction === 'buy' ? '买入' : '卖出';
  const row = document.createElement('tr');
  row.innerHTML = '<td>' + sig.scanned_at + '</td>'
    + '<td><a href="/backtest?symbol=' + sig.symbol + '&strategy=' + sig.strategy + '">'
    + sig.symbol + '</a></td>'
    + '<td>' + sig.strategy + '</td>'
    + '<td style="color:' + dir_color + '">' + dir_text + '</td>'
    + '<td>' + sig.quantity + '</td>'
    + '<td>' + sig.price.toFixed(2) + '</td>'
    + '<td>' + sig.reason + '</td>';
  tbody.insertBefore(row, tbody.firstChild);
  document.getElementById('count').textContent = tbody.children.length;
}}
function startScan() {{
  document.getElementById('status').textContent = '扫描中...';
  const params = new URLSearchParams({{
    strategy: document.getElementById('strategy').value,
    start: document.getElementById('start').value,
    end: document.getElementById('end').value,
  }});
  fetch('/api/scan?' + params)
    .then(r => r.json())
    .then(data => {{
      if (data.error) {{
        document.getElementById('status').textContent = data.error;
        return;
      }}
      data.signals.forEach(sig => addSignalRow(sig));
      document.getElementById('status').textContent =
        '完成：' + data.count + ' 条信号';
    }})
    .catch(e => {{
      document.getElementById('status').textContent = '错误: ' + e;
    }});
}}
connect();
</script></head><body>
<h1><a href="/">模拟盘信号</a></h1>
<div class="card">
<div class="grid">
<div><label>策略</label><select id="strategy">{strat_opts}</select></div>
<div><label>起始日</label><input id="start" value="{start}" type="date"></div>
<div><label>结束日</label><input id="end" value="{end}" type="date"></div>
<div><label>&nbsp;</label><button onclick="startScan()">扫描信号</button></div>
</div></div>
<div class="card">
<h3 style="margin-bottom:0.5rem;font-weight:400;">
信号列表（共 <span id="count">0</span> 条）
<span id="status" style="color:#888;margin-left:1rem;"></span>
</h3>
<table>
<tr><th>时间</th><th>标的</th><th>策略</th><th>方向</th><th>数量</th><th>价格</th><th>原因</th></tr>
<tbody id="signals"></tbody>
</table></div>
</body></html>"""
