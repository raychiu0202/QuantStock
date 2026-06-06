"""Web 页面 — 实战信号服务。

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from qs.signal.portfolio import PortfolioManager
from qs.signal.service import SignalService
from qs.signal.types import Holding
from qs.web.data_pages import _get_stock_names_batch
from qs.web.nav import (
    _PAGE_FOOTER,
    _SEARCH_SELECT_JS,
    _build_nav,
    _page_wrap_start,
)

router = APIRouter(tags=["signal"])

# 防重入标志
_running = False

_REGIME_CN = {"bullish": "牛市", "bearish": "熊市", "ranging": "震荡"}
_REGIME_ICON = {"bullish": "↑", "bearish": "↓", "ranging": "→"}
_STATUS_BADGE = {"safe": "安全", "warning": "注意", "danger": "危险"}
_SIGNAL_DIR = Path("data/signals")


def _f(d: dict[str, object], key: str, default: float = 0.0) -> float:
    """从 dict[str, object] 中安全提取 float 值。"""
    return float(d.get(key, default))  # type: ignore[arg-type]


# ── 辅助函数 ──────────────────────────────────────────


def _load_today_signal() -> dict[str, object] | None:
    """加载今日信号 JSON，不存在返回 None。"""
    today = date.today().isoformat()
    path = _SIGNAL_DIR / f"{today}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]
    except (json.JSONDecodeError, OSError):
        return None


def _load_history(limit: int = 14) -> list[dict[str, object]]:
    """扫描历史信号文件，按日期倒序。"""
    if not _SIGNAL_DIR.exists():
        return []
    items: list[dict[str, object]] = []
    for f in sorted(_SIGNAL_DIR.glob("*.json"), reverse=True)[:limit]:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            items.append(d)
        except (json.JSONDecodeError, OSError):
            continue
    return items


def _render_regime_card(data: dict[str, object] | None) -> str:
    """渲染市场状态卡片。"""
    if data is None:
        return """<div class="card regime-card regime-ranging">
  <div class="regime-icon">?</div>
  <div class="regime-info"><h2>尚未运行</h2>
    <div class="text-muted">点击下方按钮运行信号分析</div></div>
</div>"""

    regime = str(data.get("market_regime", "ranging"))
    pos_pct = _f(data, "suggested_position_pct")
    cn = _REGIME_CN.get(regime, regime)
    icon = _REGIME_ICON.get(regime, "?")
    return f"""<div class="card regime-card regime-{regime}">
  <div class="regime-icon">{icon}</div>
  <div class="regime-info">
    <h2>大盘状态：{cn}</h2>
    <div class="text-muted">建议仓位：{pos_pct:.0%}</div>
  </div>
</div>"""


def _render_buy_table(signals: list[dict[str, object]], name_map: dict[str, str]) -> str:
    """渲染买入信号表格。"""
    if not signals:
        return '<div class="empty-state"><p>暂无买入信号</p></div>'
    rows = ""
    for s in signals:
        score = _f(s, "score")
        pct = min(max(score, 0), 1.0) * 100
        sym = str(s.get("symbol", ""))
        name = name_map.get(sym, "")
        name_cell = f"{name}<br><span class='text-muted'>{sym}</span>" if name else sym
        rows += f"""<tr>
  <td>{s.get("rank", "-")}</td>
  <td><a href="/?symbol={sym}">{name_cell}</a></td>
  <td>{s.get("suggested_price", 0):.2f}</td>
  <td>{s.get("stop_loss_price", 0):.2f}</td>
  <td><div class="score-bar"><div class="score-fill" style="width:{pct:.0f}%"></div></div></td>
  <td>{score:.2f}</td>
  <td>{s.get("suggested_quantity", 0)}</td>
  <td class="text-sm">{s.get("reason", "")}</td>
</tr>"""
    return f"""<table><thead><tr>
  <th>排名</th><th>代码</th><th>建议价</th><th>止损价</th>
  <th colspan="2">得分</th><th>数量</th><th>理由</th>
</tr></thead><tbody>{rows}</tbody></table>"""


def _render_sell_table(signals: list[dict[str, object]], name_map: dict[str, str]) -> str:
    """渲染卖出信号表格。"""
    if not signals:
        return '<div class="empty-state"><p>暂无卖出信号</p></div>'
    rows = ""
    for s in signals:
        pnl = _f(s, "pnl_pct")
        cls = "positive" if pnl >= 0 else "negative"
        sym = str(s.get("symbol", ""))
        name = name_map.get(sym, "")
        name_cell = f"{name}<br><span class='text-muted'>{sym}</span>" if name else sym
        rows += f"""<tr>
  <td>{name_cell}</td>
  <td>{_f(s, "current_price"):.2f}</td>
  <td>{_f(s, "entry_price"):.2f}</td>
  <td class="{cls}">{pnl:+.1%}</td>
  <td class="text-sm">{s.get("reason", "")}</td>
</tr>"""
    return f"""<table><thead><tr>
  <th>代码</th><th>当前价</th><th>买入价</th><th>盈亏</th><th>原因</th>
</tr></thead><tbody>{rows}</tbody></table>"""


def _render_holdings_table(statuses: list[dict[str, object]], name_map: dict[str, str]) -> str:
    """渲染持仓监控表格。"""
    if not statuses:
        return '<div class="empty-state"><p>暂无持仓</p></div>'
    rows = ""
    for h in statuses:
        pnl = _f(h, "pnl_pct")
        cls = "positive" if pnl >= 0 else "negative"
        status = str(h.get("status", "safe"))
        badge_cls = f"status-{status}"
        badge_text = _STATUS_BADGE.get(status, status)
        sym = str(h.get("symbol", ""))
        name = name_map.get(sym, "")
        name_cell = f"{name}<br><span class='text-muted'>{sym}</span>" if name else sym
        rows += f"""<tr>
  <td>{name_cell}</td>
  <td>{_f(h, "entry_price"):.2f}</td>
  <td>{_f(h, "current_price"):.2f}</td>
  <td class="{cls}">{pnl:+.1%}</td>
  <td>{_f(h, "stop_loss_price"):.2f}</td>
  <td><span class="status-badge {badge_cls}">{badge_text}</span></td>
</tr>"""
    return f"""<table><thead><tr>
  <th>代码</th><th>买入价</th><th>当前价</th><th>盈亏</th>
  <th>止损线</th><th>状态</th>
</tr></thead><tbody>{rows}</tbody></table>"""


def _render_portfolio_section(holdings: list[Holding], name_map: dict[str, str]) -> str:
    """渲染持仓管理区域（添加表单 + 持仓列表）。"""
    today_str = date.today().isoformat()
    rows = ""
    for h in holdings:
        sym = getattr(h, "symbol", "")
        price = getattr(h, "entry_price", 0)
        qty = getattr(h, "quantity", 0)
        d = getattr(h, "entry_date", "")
        name = name_map.get(sym, "")
        name_cell = f"{name}<br><span class='text-muted'>{sym}</span>" if name else sym
        rows += f"""<tr>
  <td>{name_cell}</td><td>{price:.2f}</td><td>{qty}</td><td>{d}</td>
  <td><button class="btn-del" onclick="removeHolding('{sym}')">删除</button></td>
</tr>"""

    holdings_html = ""
    if rows:
        holdings_html = f"""<table style="margin-top:0.75rem"><thead><tr>
  <th>代码</th><th>买入价</th><th>数量</th><th>日期</th><th>操作</th>
</tr></thead><tbody>{rows}</tbody></table>"""
    else:
        holdings_html = '<div class="empty-state"><p>暂无持仓，请在上方添加</p></div>'

    return f"""<div class="card">
  <div class="section-header"><span class="icon">💼</span><h3>持仓管理</h3></div>
  <div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr auto;gap:0.6rem;align-items:end">
    <div><label>股票代码</label><input id="add-symbol" placeholder="如 600519"></div>
    <div><label>买入价格</label><input id="add-price" type="number" step="0.01"></div>
    <div><label>数量（股）</label><input id="add-quantity" type="number" step="100"></div>
    <div><label>买入日期</label><input id="add-date" type="date" value="{today_str}"></div>
    <div><label>&nbsp;</label><button onclick="addHolding()">添加</button></div>
  </div>
  <div id="add-result"></div>
  {holdings_html}
</div>"""


def _render_history_table(items: list[dict[str, object]]) -> str:
    """渲染历史信号列表。"""
    if not items:
        return '<div class="empty-state"><p>暂无历史信号</p></div>'
    rows = ""
    for d in items:
        dt = str(d.get("date", ""))
        regime = str(d.get("market_regime", ""))
        cn = _REGIME_CN.get(regime, regime)
        pos = _f(d, "suggested_position_pct")
        nb = len(d.get("buy_signals", []))  # type: ignore[arg-type]
        ns = len(d.get("sell_signals", []))  # type: ignore[arg-type]
        nh = len(d.get("holdings_status", []))  # type: ignore[arg-type]
        rows += f"""<tr>
  <td><a href="/signal/history/{dt}">{dt}</a></td>
  <td>{cn}</td><td>{pos:.0%}</td>
  <td>{nb}</td><td>{ns}</td><td>{nh}</td>
</tr>"""
    return f"""<table><thead><tr>
  <th>日期</th><th>市场状态</th><th>仓位</th>
  <th>买入</th><th>卖出</th><th>持仓</th>
</tr></thead><tbody>{rows}</tbody></table>"""


def _build_signal_page(
    signal_data: dict[str, object] | None,
    holdings: list[Holding],
    history: list[dict[str, object]],
    nav_active: str = "/signal",
) -> str:
    """构建完整的信号页面 HTML。"""
    regime_card = _render_regime_card(signal_data)

    buys: list[dict[str, object]] = []
    sells: list[dict[str, object]] = []
    holdings_status: list[dict[str, object]] = []
    data_date = ""
    if signal_data:
        buys = signal_data.get("buy_signals", []) or []  # type: ignore[assignment]
        sells = signal_data.get("sell_signals", []) or []  # type: ignore[assignment]
        holdings_status = signal_data.get("holdings_status", []) or []  # type: ignore[assignment]
        data_date = str(signal_data.get("data_date", ""))

    # 收集所有代码，批量获取中文名
    all_codes: list[str] = []
    for s in buys:
        all_codes.append(str(s.get("symbol", "")))
    for s in sells:
        all_codes.append(str(s.get("symbol", "")))
    for h in holdings_status:
        all_codes.append(str(h.get("symbol", "")))
    for hh in holdings:
        all_codes.append(getattr(hh, "symbol", ""))
    name_map = _get_stock_names_batch(all_codes)

    # 数据日期提示
    date_hint = ""
    if data_date:
        date_hint = (
            f'<div class="text-muted" style="margin-bottom:0.5rem">价格数据截至: {data_date}</div>'
        )

    content = f"""{_page_wrap_start("实战信号")}
{regime_card}

<div class="card" style="display:flex;justify-content:space-between;align-items:center">
  <h1>实战信号</h1>
  <button id="run-btn" onclick="runSignal()">运行信号分析</button>
</div>
{date_hint}
<div id="run-status"></div>

<div class="card">
  <div class="section-header"><span class="icon">📈</span><h3>买入信号</h3></div>
  {_render_buy_table(buys, name_map)}
</div>

<div class="card">
  <div class="section-header"><span class="icon">📉</span><h3>卖出信号</h3></div>
  {_render_sell_table(sells, name_map)}
</div>

<div class="card">
  <div class="section-header"><span class="icon">📊</span><h3>持仓监控</h3></div>
  {_render_holdings_table(holdings_status, name_map)}
</div>

{_render_portfolio_section(holdings, name_map)}

<div class="card">
  <div class="section-header"><span class="icon">📅</span><h3>历史信号</h3></div>
  {_render_history_table(history)}
</div>

<div class="page-help">
  <h4>使用说明</h4>
  <ol>
    <li>在「持仓管理」中添加你的当前持仓（买入价、数量、日期）</li>
    <li>点击「运行信号分析」生成今日操作建议</li>
    <li>系统会自动检查止损止盈、用 ML 模型推荐新买入标的</li>
    <li>无 ML 模型时降级为纯持仓监控模式</li>
  </ol>
</div>

<script>
var _running = false;
function runSignal() {{
  if (_running) return;
  _running = true;
  var btn = document.getElementById('run-btn');
  var st = document.getElementById('run-status');
  btn.disabled = true;
  btn.textContent = '分析中...';
  st.innerHTML = '<div class="alert alert-info">正在运行信号分析，请稍候...</div>';
  fetch('/api/signal/run').then(function(r) {{ return r.json(); }})
    .then(function(data) {{
      if (data.ok) {{ location.reload(); }}
      else {{ st.innerHTML = '<div class="alert alert-error">' + (data.error || '分析失败') + '</div>'; btn.disabled = false; btn.textContent = '运行信号分析'; _running = false; }}
    }}).catch(function(e) {{
      st.innerHTML = '<div class="alert alert-error">网络错误: ' + e + '</div>';
      btn.disabled = false; btn.textContent = '运行信号分析'; _running = false;
    }});
}}

function addHolding() {{
  var sym = document.getElementById('add-symbol').value.trim();
  var price = document.getElementById('add-price').value;
  var qty = document.getElementById('add-quantity').value;
  var d = document.getElementById('add-date').value;
  var st = document.getElementById('add-result');
  if (!sym || !price || !qty) {{ st.innerHTML = '<div class="alert alert-error">请填写完整信息</div>'; return; }}
  fetch('/api/signal/portfolio/add?symbol=' + sym + '&price=' + price + '&quantity=' + qty + '&entry_date=' + d, {{method:'POST'}})
    .then(function(r) {{ return r.json(); }})
    .then(function(data) {{ if (data.ok) {{ location.reload(); }} else {{ st.innerHTML = '<div class="alert alert-error">' + (data.error || '添加失败') + '</div>'; }} }})
    .catch(function() {{ st.innerHTML = '<div class="alert alert-error">网络错误</div>'; }});
}}

function removeHolding(sym) {{
  fetch('/api/signal/portfolio/remove?symbol=' + sym, {{method:'POST'}})
    .then(function(r) {{ return r.json(); }})
    .then(function(data) {{ if (data.ok) {{ location.reload(); }} }});
}}
</script>
{_SEARCH_SELECT_JS}
{_PAGE_FOOTER}"""
    # 替换 nav 为正确的 active 状态
    content = content.replace(_build_nav(""), _build_nav(nav_active), 1)
    return content


# ── 页面路由 ──────────────────────────────────────────


@router.get("/signal", response_class=HTMLResponse)
async def signal_page(request: Request) -> str:
    """信号主页面。"""
    signal_data = _load_today_signal()
    holdings = PortfolioManager().load()
    history = _load_history()
    return _build_signal_page(signal_data, holdings, history)


@router.get("/signal/history/{dt}", response_class=HTMLResponse)
async def signal_history_page(dt: str) -> str:
    """查看历史信号。"""
    path = _SIGNAL_DIR / f"{dt}.json"
    signal_data = None
    if path.exists():
        with contextlib.suppress(json.JSONDecodeError, OSError):
            signal_data = json.loads(path.read_text(encoding="utf-8"))

    holdings = PortfolioManager().load()
    history = _load_history()
    html = _build_signal_page(signal_data, holdings, history)

    # 在标题后插入返回链接
    back_link = f'<div style="margin-bottom:1rem"><a href="/signal">&larr; 返回今日信号</a> &nbsp; 查看历史: {dt}</div>'
    html = html.replace("<h1>实战信号</h1>", f"<h1>实战信号 — {dt}</h1>{back_link}", 1)
    return html


# ── API 路由 ──────────────────────────────────────────


@router.get("/api/signal/run")
async def api_signal_run() -> JSONResponse:
    """触发信号分析。"""
    global _running
    if _running:
        return JSONResponse({"ok": False, "error": "信号分析正在运行中，请稍候"})

    _running = True
    try:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _run_signal_sync)
        return JSONResponse({"ok": True})
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)})
    finally:
        _running = False


def _run_signal_sync() -> None:
    """同步运行信号分析（在线程池中执行）。"""
    svc = SignalService()
    svc.daily()


@router.post("/api/signal/portfolio/add")
async def api_portfolio_add(request: Request) -> JSONResponse:
    """添加持仓。"""
    params = request.query_params
    symbol = params.get("symbol", "").strip()
    price_str = params.get("price", "")
    quantity_str = params.get("quantity", "")
    entry_date = params.get("entry_date", date.today().isoformat())

    if not symbol or not price_str or not quantity_str:
        return JSONResponse({"ok": False, "error": "缺少必填字段"})

    try:
        price = float(price_str)
        quantity = int(quantity_str)
    except (ValueError, TypeError):
        return JSONResponse({"ok": False, "error": "价格或数量格式错误"})

    mgr = PortfolioManager()
    mgr.add(symbol, price, quantity, entry_date)
    return JSONResponse({"ok": True})


@router.post("/api/signal/portfolio/remove")
async def api_portfolio_remove(request: Request) -> JSONResponse:
    """移除持仓。"""
    symbol = request.query_params.get("symbol", "").strip()
    if not symbol:
        return JSONResponse({"ok": False, "error": "缺少标的代码"})

    mgr = PortfolioManager()
    removed = mgr.remove(symbol)
    if removed:
        return JSONResponse({"ok": True})
    return JSONResponse({"ok": False, "error": f"未找到持仓: {symbol}"})


@router.get("/api/signal/history")
async def api_signal_history() -> JSONResponse:
    """历史信号列表 API。"""
    return JSONResponse({"history": _load_history()})
