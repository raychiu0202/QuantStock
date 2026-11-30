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
_ACTION_CN = {
    "entry": "建仓买入",
    "add": "加仓",
    "reduce": "减仓",
    "exit": "清仓卖出",
    "hold": "持有",
    "none": "观望",
}
_ACTION_BADGE = {
    "entry": "status-safe",
    "add": "status-safe",
    "reduce": "status-warning",
    "exit": "status-danger",
    "hold": "status-hold",
    "none": "status-none",
}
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
    cap = _f(data, "position_cap", _f(data, "suggested_position_pct"))
    cn = _REGIME_CN.get(regime, regime)
    icon = _REGIME_ICON.get(regime, "?")
    return f"""<div class="card regime-card regime-{regime}">
  <div class="regime-icon">{icon}</div>
  <div class="regime-info">
    <h2>大盘状态：{cn}</h2>
    <div class="text-muted">总仓位上限：{cap:.0%}</div>
  </div>
</div>"""


def _render_action_table(actions: list[dict[str, object]], name_map: dict[str, str]) -> str:
    """渲染 12 只标的的每日动作表。"""
    if not actions:
        return '<div class="empty-state"><p>暂无信号，点击下方按钮运行分析</p></div>'
    rows = ""
    for a in actions:
        sym = str(a.get("symbol", ""))
        name = name_map.get(sym, "")
        name_cell = f"{name}<br><span class='text-muted'>{sym}</span>" if name else sym
        code = str(a.get("action", "none"))
        badge = _ACTION_BADGE.get(code, "status-none")
        qty = int(_f(a, "quantity"))
        qty_cell = str(qty) if qty > 0 else "-"
        rows += f"""<tr>
  <td><a href="/?symbol={sym}">{name_cell}</a></td>
  <td>{a.get("state", "")}</td>
  <td><span class="status-badge {badge}">{_ACTION_CN.get(code, code)}</span></td>
  <td>{qty_cell}</td>
  <td>{_f(a, "price"):.2f}</td>
  <td>{_f(a, "stop_price"):.2f}</td>
  <td class="text-sm">{a.get("reason", "")}</td>
</tr>"""
    return f"""<table><thead><tr>
  <th>代码</th><th>状态</th><th>建议</th><th>数量</th>
  <th>参考价</th><th>止损价</th><th>理由</th>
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
        cap = _f(d, "position_cap", _f(d, "suggested_position_pct"))
        raw_actions = d.get("actions", [])
        actions: list[dict[str, object]] = raw_actions if isinstance(raw_actions, list) else []
        nb = sum(1 for a in actions if a.get("action") in ("entry", "add"))
        ns = sum(1 for a in actions if a.get("action") in ("reduce", "exit"))
        nh = sum(1 for a in actions if a.get("action") == "hold")
        rows += f"""<tr>
  <td><a href="/signal/history/{dt}">{dt}</a></td>
  <td>{cn}</td><td>{cap:.0%}</td>
  <td>{nb}</td><td>{ns}</td><td>{nh}</td>
</tr>"""
    return f"""<table><thead><tr>
  <th>日期</th><th>市场状态</th><th>仓位上限</th>
  <th>买入</th><th>卖出</th><th>持有</th>
</tr></thead><tbody>{rows}</tbody></table>"""


def _build_signal_page(
    signal_data: dict[str, object] | None,
    holdings: list[Holding],
    history: list[dict[str, object]],
    nav_active: str = "/signal",
) -> str:
    """构建完整的信号页面 HTML。"""
    regime_card = _render_regime_card(signal_data)

    actions: list[dict[str, object]] = []
    data_date = ""
    if signal_data:
        raw_actions = signal_data.get("actions", [])
        actions = raw_actions if isinstance(raw_actions, list) else []
        data_date = str(signal_data.get("data_date", ""))

    # 收集所有代码，批量获取中文名
    all_codes: list[str] = [str(a.get("symbol", "")) for a in actions]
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
<style>
.status-hold {{ background:#eff6ff; color:#2563eb; }}
.status-none {{ background:#f3f4f6; color:#6b7280; }}
</style>
{regime_card}

<div class="card" style="display:flex;justify-content:space-between;align-items:center">
  <h1>实战信号</h1>
  <button id="run-btn" onclick="runSignal()">运行信号分析</button>
</div>
{date_hint}
<div id="run-status"></div>

<div class="card">
  <div class="section-header"><span class="icon">📈</span><h3>今日操作建议</h3></div>
  {_render_action_table(actions, name_map)}
</div>

{_render_portfolio_section(holdings, name_map)}

<div class="card">
  <div class="section-header"><span class="icon">📅</span><h3>历史信号</h3></div>
  {_render_history_table(history)}
</div>

<div class="page-help">
  <h4>使用说明</h4>
  <ol>
    <li>收盘后点击「运行信号分析」，按表格建议在次日开盘操作</li>
    <li>买入/加仓/减仓/清仓后，在「持仓管理」中同步真实持仓</li>
    <li>建仓最多 5 只，单笔风险 0.5%，止损价以表格为准</li>
    <li>熊市只管理持仓、不建新仓；无信号时耐心等待</li>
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
