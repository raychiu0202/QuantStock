"""Web 页面 — 实战信号服务。

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import Callable
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from qs.signal.detail import SymbolDetail, build_symbol_detail
from qs.signal.portfolio import PortfolioManager
from qs.signal.service import SignalService
from qs.signal.types import Holding, SignalConfig
from qs.web.data_pages import _get_stock_names_batch
from qs.web.kline import aggregate_bars, render_kline_svg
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
# 排序用：卖出优先，其次买入，持有/观望靠后
_ACTION_SORT = {"exit": 0, "reduce": 1, "add": 2, "entry": 3, "hold": 4, "none": 5}
_SIGNAL_DIR = Path("data/signals")

_PERIOD_CN = {"day": "日线", "week": "周线", "month": "月线"}
_SPAN_OPTIONS = (60, 120, 250)


def _f(d: dict[str, object], key: str, default: float = 0.0) -> float:
    """从 dict[str, object] 中安全提取 float 值。"""
    return float(d.get(key, default))  # type: ignore[arg-type]


def _price(value: float) -> str:
    """价格显示：10 元以下保留 3 位小数，避免低价 ETF 失真。"""
    if not value:
        return "-"
    return f"{value:.3f}" if abs(value) < 10 else f"{value:.2f}"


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


def _display_name(item: dict[str, object], name_map: dict[str, str]) -> str:
    """优先用信号报告里的中文名，缺失时回退到名称服务。"""
    sym = str(item.get("symbol", ""))
    return str(item.get("name") or name_map.get(sym, ""))


def _opt_float(d: dict[str, object], key: str) -> float | None:
    """可选数值：缺失或非法返回 None（用于兼容旧信号文件）。"""
    value = d.get(key)
    if value is None:
        return None
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _pnl_class(value: float) -> str:
    return "positive" if value > 0 else ("negative" if value < 0 else "text-muted")


def _render_action_table(
    actions: list[dict[str, object]],
    name_map: dict[str, str],
    holdings: list[Holding],
    capital: float,
) -> str:
    """渲染交易池标的的每日动作表（支持点击表头排序）。"""
    if not actions:
        return '<div class="empty-state"><p>暂无信号，点击下方按钮运行分析</p></div>'

    held_by_symbol = {h.symbol: h for h in holdings}
    rows = ""
    for a in actions:
        sym = str(a.get("symbol", ""))
        name = _display_name(a, name_map)
        name_cell = f"{name}<br><span class='text-muted'>{sym}</span>" if name else sym

        code = str(a.get("action", "none"))
        badge = _ACTION_BADGE.get(code, "status-none")
        suggest_qty = int(_f(a, "quantity"))
        suggest_html = f"{suggest_qty} 股" if suggest_qty > 0 else ""

        price = _f(a, "price")
        stop = _f(a, "stop_price")
        stop_cell = _price(stop)

        holding = held_by_symbol.get(sym)
        held_qty = holding.quantity if holding else 0
        if holding is not None:
            cost = holding.avg_cost or holding.entry_price
            pnl = (price - cost) * held_qty
            pnl_pct = price / cost - 1.0 if cost > 0 else 0.0
            weight = held_qty * price / capital if capital > 0 else 0.0
            cost_cell = _price(cost)
            pnl_cell = f'<span class="{_pnl_class(pnl)}">{pnl:+,.0f}（{pnl_pct:+.1%}）</span>'
            weight_cell = f"{weight:.1%}"
            held_cell = str(held_qty)
        else:
            cost = 0.0
            pnl = 0.0
            weight = 0.0
            cost_cell = "-"
            pnl_cell = "-"
            weight_cell = "-"
            held_cell = "-"

        potential = _opt_float(a, "potential")
        if potential is None:
            potential_cell = "-"
            potential_sort = -1.0
        else:
            potential_cell = f"{potential:.1f}"
            potential_sort = potential

        rows += f"""<tr>
  <td data-key="symbol" data-v="{name or sym}">
    <a href="/signal/detail/{sym}">{name_cell}</a></td>
  <td data-key="state" data-v="{a.get("state", "")}">{a.get("state", "")}</td>
  <td data-key="action" data-type="num" data-v="{_ACTION_SORT.get(code, 9)}">
    <span class="status-badge {badge}">{_ACTION_CN.get(code, code)}</span>
    <div class="text-muted">{suggest_html}</div></td>
  <td data-key="held" data-type="num" data-v="{held_qty}">{held_cell}</td>
  <td data-key="cost" data-type="num" data-v="{cost}">{cost_cell}</td>
  <td data-key="price" data-type="num" data-v="{price}">{_price(price)}</td>
  <td data-key="pnl" data-type="num" data-v="{pnl}">{pnl_cell}</td>
  <td data-key="weight" data-type="num" data-v="{weight}">{weight_cell}</td>
  <td data-key="stop" data-type="num" data-v="{stop}">{stop_cell}</td>
  <td data-key="potential" data-type="num" data-v="{potential_sort}">{potential_cell}</td>
  <td data-key="reason" data-v="{a.get("reason", "")}" class="text-sm">
    {a.get("reason", "")}</td>
  <td><a href="/signal/detail/{sym}" class="detail-link">详情 →</a></td>
</tr>"""
    return f"""<div style="overflow-x:auto"><table data-sortable><thead><tr>
  <th data-key="symbol">标的</th>
  <th data-key="state">状态</th>
  <th data-key="action" data-type="num">建议</th>
  <th data-key="held" data-type="num">持仓</th>
  <th data-key="cost" data-type="num">成本</th>
  <th data-key="price" data-type="num">现价</th>
  <th data-key="pnl" data-type="num">盈亏</th>
  <th data-key="weight" data-type="num">仓位</th>
  <th data-key="stop" data-type="num">止损</th>
  <th data-key="potential" data-type="num">潜力分</th>
  <th data-key="reason">理由</th>
  <th>详情</th>
</tr></thead><tbody>{rows}</tbody></table></div>"""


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
  <td>{name_cell}</td><td>{_price(price)}</td><td>{qty}</td><td>{d}</td>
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


def _load_symbols() -> list[str]:
    """读取交易池标的；配置缺失时用默认 12 只。"""
    path = Path("signal/config.json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        raw = data.get("symbols")
        if isinstance(raw, list) and raw:
            return [str(s) for s in raw]
    except (json.JSONDecodeError, OSError):
        pass
    return list(SignalConfig().symbols)


def _render_symbol_pool(symbols: list[str], name_map: dict[str, str]) -> str:
    """渲染标的池管理（自选增删）。"""
    chips = ""
    for sym in symbols:
        name = name_map.get(sym, "")
        label = f"{name} <small>{sym}</small>" if name else sym
        chips += (
            f'<span class="symbol-chip">{label}'
            f'<button class="chip-del" title="从标的池删除" '
            f"onclick=\"removeWatchSymbol('{sym}')\">×</button></span>"
        )
    if not chips:
        chips = '<span class="text-muted">暂无标的</span>'

    return f"""<div class="card">
  <div class="section-header"><span class="icon">⭐</span><h3>标的池管理（自选）</h3></div>
  <p class="text-muted" style="margin-bottom:0.6rem">
    加入后会参与每日趋势分析；本地缺少数据时自动下载。</p>
  <div style="display:flex;gap:0.6rem;align-items:end;max-width:520px">
    <div style="flex:1"><label>新增标的代码</label>
      <input id="watch-symbol" placeholder="6 位代码，如 600519 或 518880"></div>
    <button id="watch-add-btn" onclick="addWatchSymbol()">添加</button>
  </div>
  <div id="watch-result"></div>
  <div class="symbol-chips">{chips}</div>
</div>"""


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

    symbols = _load_symbols()
    capital = _f(signal_data, "capital", 100_000.0) if signal_data else 100_000.0

    # 收集所有代码，批量获取中文名
    all_codes: list[str] = [str(a.get("symbol", "")) for a in actions]
    all_codes.extend(symbols)
    for hh in holdings:
        all_codes.append(getattr(hh, "symbol", ""))
    name_map = _get_stock_names_batch(all_codes)

    # 数据日期提示
    date_hint = ""
    if data_date:
        date_hint = (
            f'<div class="text-muted" style="margin-bottom:0.5rem">价格数据截至: {data_date}</div>'
        )

    content = f"""{_page_wrap_start("趋势交易")}
<style>
.status-hold {{ background:#eff6ff; color:#2563eb; }}
.status-none {{ background:#f3f4f6; color:#6b7280; }}
.detail-link {{ font-size:0.82rem; white-space:nowrap; }}
.symbol-chips {{ display:flex; flex-wrap:wrap; gap:0.45rem; margin-top:0.75rem; }}
.symbol-chip {{ display:inline-flex; align-items:center; gap:0.35rem;
  background:#f1f5f9; border:1px solid #e2e8f0; border-radius:20px;
  padding:0.25rem 0.5rem 0.25rem 0.75rem; font-size:0.82rem; color:#334155; }}
.symbol-chip small {{ color:#94a3b8; }}
.chip-del {{ background:none; border:none; box-shadow:none; padding:0 0.2rem;
  color:#94a3b8; font-size:0.95rem; cursor:pointer; }}
.chip-del:hover {{ color:#dc2626; background:transparent; box-shadow:none; }}
th.sortable {{ cursor:pointer; user-select:none; white-space:nowrap; }}
th.sortable::after {{ content:' ↕'; color:#cbd5e1; font-size:0.7rem; }}
th[data-dir=asc]::after {{ content:' ↑'; color:#2563eb; }}
th[data-dir=desc]::after {{ content:' ↓'; color:#2563eb; }}
</style>
{regime_card}

<div class="card" style="display:flex;justify-content:space-between;align-items:center">
  <h1>趋势交易</h1>
  <button id="run-btn" onclick="runSignal()">运行信号分析</button>
</div>
{date_hint}
<div id="run-status"></div>

{_render_symbol_pool(symbols, name_map)}

<div class="card">
  <div class="section-header"><span class="icon">📈</span><h3>今日操作建议</h3></div>
  <p class="text-muted" style="margin-bottom:0.6rem">
    点击表头可排序：盈亏、仓位、成本、现价、潜力分等。</p>
  {_render_action_table(actions, name_map, holdings, capital)}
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
    <li><b>潜力分</b>：综合趋势、突破、量能、动量的 0~100 分，越高表示当前形态越强，
      仅用于排序参考，不是收益保证</li>
    <li>点击表头可按盈亏、仓位、成本、现价、潜力分等排序；再次点击切换升/降序</li>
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

function addWatchSymbol() {{
  var input = document.getElementById('watch-symbol');
  var btn = document.getElementById('watch-add-btn');
  var st = document.getElementById('watch-result');
  var sym = (input.value || '').trim();
  if (!sym) {{ st.innerHTML = '<div class="alert alert-error">请输入标的代码</div>'; return; }}
  btn.disabled = true; btn.textContent = '添加中...';
  st.innerHTML = '<div class="alert alert-info">正在下载数据并加入标的池，可能需要十几秒...</div>';
  fetch('/api/signal/symbols/add?symbol=' + encodeURIComponent(sym), {{method:'POST'}})
    .then(function(r) {{ return r.json(); }})
    .then(function(data) {{
      if (data.ok) {{ location.reload(); }}
      else {{
        st.innerHTML = '<div class="alert alert-error">' + (data.error || '添加失败') + '</div>';
        btn.disabled = false; btn.textContent = '添加';
      }}
    }}).catch(function() {{
      st.innerHTML = '<div class="alert alert-error">网络错误</div>';
      btn.disabled = false; btn.textContent = '添加';
    }});
}}

function removeWatchSymbol(sym) {{
  if (!confirm('确定从标的池移除 ' + sym + ' 吗？')) return;
  fetch('/api/signal/symbols/remove?symbol=' + encodeURIComponent(sym), {{method:'POST'}})
    .then(function(r) {{ return r.json(); }})
    .then(function(data) {{
      if (data.ok) {{ location.reload(); }} else {{ alert(data.error || '删除失败'); }}
    }}).catch(function() {{ alert('网络错误'); }});
}}

function initSortableTables() {{
  document.querySelectorAll('table[data-sortable] th[data-key]').forEach(function(th) {{
    th.classList.add('sortable');
    th.addEventListener('click', function() {{
      var table = th.closest('table');
      var tbody = table.tBodies[0];
      var key = th.getAttribute('data-key');
      var numeric = th.getAttribute('data-type') === 'num';
      var asc = th.getAttribute('data-dir') !== 'asc';
      table.querySelectorAll('th[data-key]').forEach(function(h) {{
        if (h !== th) h.removeAttribute('data-dir');
      }});
      th.setAttribute('data-dir', asc ? 'asc' : 'desc');
      var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr'));
      rows.sort(function(a, b) {{
        var ac = a.querySelector('[data-key="' + key + '"]');
        var bc = b.querySelector('[data-key="' + key + '"]');
        var av = ac ? (ac.getAttribute('data-v') || '') : '';
        var bv = bc ? (bc.getAttribute('data-v') || '') : '';
        var cmp;
        if (numeric) {{ cmp = (parseFloat(av) || 0) - (parseFloat(bv) || 0); }}
        else {{ cmp = av.localeCompare(bv, 'zh-Hans-CN'); }}
        return asc ? cmp : -cmp;
      }});
      rows.forEach(function(r) {{ tbody.appendChild(r); }});
    }});
  }});
}}
document.addEventListener('DOMContentLoaded', initSortableTables);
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
    back_link = f'<div style="margin-bottom:1rem"><a href="/signal">&larr; 返回趋势交易</a> &nbsp; 查看历史: {dt}</div>'
    html = html.replace("<h1>趋势交易</h1>", f"<h1>趋势交易 — {dt}</h1>{back_link}", 1)
    return html


def _chart_controls(symbol: str, period: str, span: int) -> str:
    """K 线周期与区间切换按钮（链接刷新）。"""

    def link(url: str, text: str, active: bool) -> str:
        cls = ' class="active"' if active else ""
        return f'<a href="{url}"{cls}>{text}</a>'

    periods_text = "".join(
        link(f"/signal/detail/{symbol}?period={p}&span={span}", label, p == period)
        for p, label in _PERIOD_CN.items()
    )
    spans_text = "".join(
        link(f"/signal/detail/{symbol}?period={period}&span={s}", f"{s} 根", s == span)
        for s in _SPAN_OPTIONS
    )
    return (
        '<div class="chart-controls">'
        f'<div class="group"><span>周期</span>{periods_text}</div>'
        f'<div class="group"><span>区间</span>{spans_text}</div>'
        "</div>"
    )


def _build_detail_page(detail: SymbolDetail, period: str = "day", span: int = 120) -> str:
    """构建单只标的的详情页 HTML。"""
    name = detail.name or detail.symbol
    regime_cn = _REGIME_CN.get(detail.regime, detail.regime)
    action_cn = _ACTION_CN.get(detail.action, detail.action)
    badge = _ACTION_BADGE.get(detail.action, "status-none")
    qty = str(detail.quantity) if detail.quantity > 0 else "-"
    stop = _price(detail.stop_price)

    holding_html = ""
    if detail.holding is not None:
        h = detail.holding
        holding_html = (
            f'<div class="holding-line">当前持仓：{h.quantity} 股，'
            f"买入价 {_price(h.entry_price)}，买入日期 {h.entry_date}</div>"
        )

    factor_html = "".join(
        f'<div class="factor-item"><div class="k">{label}</div><div class="v">{value}</div></div>'
        for label, value in detail.factors
    )

    condition_rows = ""
    for c in detail.conditions:
        mark = (
            '<span class="cond-pass">✓ 通过</span>'
            if c.passed
            else '<span class="cond-fail">✗ 未通过</span>'
        )
        condition_rows += (
            f"<tr><td>{c.label}</td><td>{c.current}</td>"
            f'<td class="text-muted">{c.required}</td><td>{mark}</td></tr>'
        )

    volume_html = "".join(f"<li>{s}</li>" for s in detail.volume_analysis)
    chart_bars = detail.bars if period == "day" else aggregate_bars(detail.bars, period)
    chart_bars = chart_bars.tail(span)
    chart = render_kline_svg(chart_bars)
    period_cn = _PERIOD_CN.get(period, "日线")
    controls = _chart_controls(detail.symbol, period, span)

    content = f"""{_page_wrap_start(f"{name} · 趋势交易详情")}
<style>
.detail-head {{ display:flex; justify-content:space-between; align-items:center; gap:1rem; }}
.advice-grid {{ display:grid; grid-template-columns:repeat(4,1fr); gap:0.75rem;
  margin-bottom:0.9rem; }}
.advice-reason {{ font-size:0.9rem; color:#334155; line-height:1.65; }}
.holding-line {{ margin-top:0.6rem; padding:0.5rem 0.75rem; background:#f8fafc;
  border:1px solid #e2e8f0; border-radius:8px; font-size:0.85rem; color:#475569; }}
.vp-list {{ margin-left:1.2rem; font-size:0.88rem; line-height:1.9; color:#334155; }}
.factor-grid {{ display:grid; grid-template-columns:repeat(4,1fr); gap:0.6rem; }}
.factor-item {{ background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px;
  padding:0.6rem 0.75rem; }}
.factor-item .k {{ font-size:0.74rem; color:#64748b; }}
.factor-item .v {{ font-size:0.98rem; font-weight:600; color:#0f172a; margin-top:0.15rem; }}
.cond-pass {{ color:#16a34a; font-weight:600; }}
.cond-fail {{ color:#dc2626; font-weight:600; }}
.chart-controls {{ display:flex; gap:1.5rem; flex-wrap:wrap; margin:-0.1rem 0 0.6rem;
  font-size:0.85rem; }}
.chart-controls .group {{ display:flex; gap:0.35rem; align-items:center; }}
.chart-controls .group > span {{ color:#64748b; }}
.chart-controls a {{ padding:0.12rem 0.6rem; border:1px solid #e2e8f0; border-radius:999px;
  color:#475569; text-decoration:none; }}
.chart-controls a.active {{ background:#0f172a; border-color:#0f172a; color:#fff; }}
</style>

<div style="margin-bottom:1rem"><a href="/signal">&larr; 返回趋势交易</a></div>

<div class="card detail-head">
  <div>
    <h1 style="margin-bottom:0.2rem">{name}
      <span class="text-muted" style="font-size:0.9rem">{detail.symbol}</span></h1>
    <div class="text-muted">价格数据截至 {detail.data_date} · 大盘状态：{regime_cn}</div>
  </div>
  <span class="status-badge {badge}" style="font-size:1rem;padding:0.4rem 0.9rem">
    {action_cn}</span>
</div>

<div class="card">
  <div class="section-header"><span class="icon">🧭</span><h3>当前建议</h3></div>
  <div class="advice-grid">
    <div class="metric"><div class="value">{action_cn}</div><div class="label">建议动作</div></div>
    <div class="metric"><div class="value">{qty}</div><div class="label">数量（股）</div></div>
    <div class="metric"><div class="value">{_price(detail.price)}</div><div class="label">参考价</div></div>
    <div class="metric"><div class="value">{stop}</div><div class="label">止损价</div></div>
  </div>
  <div class="advice-reason">{detail.reason or "暂无明确建议"}</div>
  {holding_html}
</div>

<div class="card">
  <div class="section-header"><span class="icon">📉</span><h3>K 线图（{period_cn} · 近 {len(chart_bars)} 根）</h3></div>
  {controls}
  <p class="text-muted" style="margin:-0.2rem 0 0.6rem">
    鼠标移到任意一根 K 线上，可查看开盘/最高/最低/收盘、涨跌幅、成交量、均线与量比。
    周期切换只影响 K 线图，规则检查仍按日线最新数据。</p>
  {chart}
</div>

<div class="card">
  <div class="section-header"><span class="icon">🔊</span><h3>量价分析</h3></div>
  <ul class="vp-list">{volume_html}</ul>
</div>

<div class="card">
  <div class="section-header"><span class="icon">📊</span><h3>常用因子</h3></div>
  <div class="factor-grid">{factor_html}</div>
</div>

<div class="card">
  <div class="section-header"><span class="icon">✅</span><h3>规则检查</h3></div>
  <table><thead><tr>
    <th>条件</th><th>当前数值</th><th>要求</th><th>结果</th>
  </tr></thead><tbody>{condition_rows}</tbody></table>
</div>

<div class="page-help">
  <h4>名词解释</h4>
  <ul>
    <li><b>量比</b>：今天成交量 ÷ 近 20 日平均成交量。大于 1.5 表示明显放量。</li>
    <li><b>MA20 / MA60</b>：20 日 / 60 日移动平均线，代表短中期趋势方向。</li>
    <li><b>ATR14</b>：近 14 日平均波动幅度，数值越大说明价格起伏越剧烈。</li>
    <li><b>RSI14</b>：0–100 的强弱指标，高于 70 偏热、低于 30 偏冷。</li>
    <li><b>60 日位置</b>：当前价处在近 60 日最低到最高区间的百分位，越接近 100% 越高。</li>
    <li><b>OBV</b>：能量潮，把上涨日成交量加上、下跌日减去，用来看资金流入还是流出。</li>
  </ul>
</div>
{_SEARCH_SELECT_JS}
{_PAGE_FOOTER}"""
    content = content.replace(_build_nav(""), _build_nav("/signal"), 1)
    return content


def _build_detail_error(message: str) -> str:
    """详情数据缺失时的友好提示页。"""
    content = f"""{_page_wrap_start("趋势交易详情")}
<div style="margin-bottom:1rem"><a href="/signal">&larr; 返回趋势交易</a></div>
<div class="card">
  <h1>无法打开详情</h1>
  <div class="alert alert-error">{message}</div>
  <p class="text-muted">请先在「数据管理」下载该标的日线数据。</p>
</div>
{_PAGE_FOOTER}"""
    content = content.replace(_build_nav(""), _build_nav("/signal"), 1)
    return content


@router.get("/signal/detail/{symbol}", response_class=HTMLResponse)
async def signal_detail_page(symbol: str, period: str = "day", span: str = "120") -> str:
    """单只标的详情：建议、K 线、量价、因子、规则检查。"""
    if period not in _PERIOD_CN:
        period = "day"
    try:
        span_value = int(span)
    except ValueError:
        span_value = 120
    if span_value not in _SPAN_OPTIONS:
        span_value = 120

    try:
        detail = build_symbol_detail(symbol)
    except (KeyError, FileNotFoundError) as exc:
        return _build_detail_error(str(exc))
    return _build_detail_page(detail, period=period, span=span_value)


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


def _refresh_after_change(svc: SignalService, prefix: str) -> str:
    """标的池变更后刷新今日报告；失败不影响变更本身。"""
    try:
        svc.daily()
    except Exception as exc:  # noqa: BLE001 — 变更已成功，报告失败只提示
        return f"{prefix}，但今日报告刷新失败：{exc}；请点击「运行信号分析」"
    return f"{prefix}，今日信号已刷新"


def _add_symbol_sync(symbol: str) -> str:
    svc = SignalService()
    sym = svc.add_symbol(symbol)
    return _refresh_after_change(svc, f"已加入 {sym}")


def _remove_symbol_sync(symbol: str) -> str:
    svc = SignalService()
    sym = svc.remove_symbol(symbol)
    return _refresh_after_change(svc, f"已移除 {sym}")


@router.post("/api/signal/symbols/add")
async def api_symbol_add(request: Request) -> JSONResponse:
    """把新标的加入交易池，缺数据时自动下载。"""
    return await _run_pool_change(_add_symbol_sync, request.query_params.get("symbol", ""))


@router.post("/api/signal/symbols/remove")
async def api_symbol_remove(request: Request) -> JSONResponse:
    """从交易池移除标的（有持仓时拒绝）。"""
    return await _run_pool_change(_remove_symbol_sync, request.query_params.get("symbol", ""))


async def _run_pool_change(action: Callable[[str], str], symbol: str) -> JSONResponse:
    """执行标的池增删，串行避免与分析任务冲突。"""
    global _running
    symbol = symbol.strip()
    if not symbol:
        return JSONResponse({"ok": False, "error": "缺少标的代码"})
    if _running:
        return JSONResponse({"ok": False, "error": "有任务正在运行，请稍候再试"})
    _running = True
    try:
        loop = asyncio.get_event_loop()
        message = await loop.run_in_executor(None, action, symbol)
        return JSONResponse({"ok": True, "message": message})
    except Exception as exc:  # noqa: BLE001 — 统一返回前端展示
        return JSONResponse({"ok": False, "error": str(exc)})
    finally:
        _running = False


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
