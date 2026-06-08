"""实时行情 + 模拟盘信号——行情查询 + WebSocket 推送 + 全市场扫描。

路由: /live, /api/live, /ws/signals, /api/scan, /simulation

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

from qs.strategy.base import Strategy
from qs.web.backtest_pages import _STRATEGIES, _get_available_symbols
from qs.web.data_pages import _get_stock_names_batch, _market_board
from qs.web.nav import _SHARED_CSS, _build_nav

router = APIRouter(tags=["live"])

# WebSocket 连接管理
_ws_clients: list[WebSocket] = []

# 最近信号缓存
_recent_signals: list[dict] = []


@router.get("/api/live")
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


@router.get("/live", response_class=HTMLResponse)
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

    name_map = _get_stock_names_batch(sym_list)
    rows = ""
    for q in quotes:
        chg = ((q.close - q.open) / q.open * 100) if q.open > 0 else 0
        chg_color = "positive" if chg >= 0 else "negative"
        name = name_map.get(q.symbol, "")
        board = _market_board(q.symbol)
        name_cell = (
            f"{name}<br><span class='text-muted'>{q.symbol} · {board}</span>" if name else q.symbol
        )
        rows += (
            f"<tr>"
            f"<td><a href='/backtest?symbol={q.symbol}'>{name_cell}</a></td>"
            f"<td>{q.open:.2f}</td>"
            f"<td>{q.high:.2f}</td>"
            f"<td>{q.low:.2f}</td>"
            f"<td class='{chg_color}' style='font-weight:600'>{q.close:.2f}</td>"
            f"<td class='{chg_color}'>{chg:+.2f}%</td>"
            f"<td>{q.volume / 10000:.0f}万</td>"
            f"<td>{q.timestamp}</td>"
            f"</tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>实时行情</title>
<style>{_SHARED_CSS}</style></head><body>
{_build_nav("/live")}
<div class="card">
<form action="/live" method="get">
<label>标的（逗号分隔，如 600519,000858,002558）</label>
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


@router.websocket("/ws/signals")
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


@router.get("/api/scan")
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
    from qs.simulation.paper_engine import PaperEngine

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


@router.get("/simulation", response_class=HTMLResponse)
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
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>模拟盘信号</title>
<style>{_SHARED_CSS}</style>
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
{_build_nav("/simulation")}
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
