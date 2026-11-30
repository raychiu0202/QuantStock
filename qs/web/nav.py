"""统一导航栏 + 共享样式。

所有 Web 页面共用 _build_nav() 生成导航，保持风格一致。

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

__all__ = ["_build_nav", "_SHARED_CSS", "_build_search_select", "_PAGE_FOOTER"]

# 导航项：(路径, 标签)
_NAV_ITEMS = [
    ("/", "首页"),
    ("/compare", "对比"),
    ("/factor", "因子"),
    ("/ml", "ML选股"),
    ("/rotation", "轮动回测"),
    ("/signal", "趋势交易"),
    ("/live", "行情"),
    ("/data", "数据管理"),
]


def _build_nav(active: str = "/") -> str:
    """构建统一导航栏 HTML。"""
    links = []
    for path, label in _NAV_ITEMS:
        is_active = path == active
        cls = "nav-link active" if is_active else "nav-link"
        links.append(f'<a href="{path}" class="{cls}">{label}</a>')
    links_html = "\n".join(links)
    return f"""<nav class="main-nav">
  <a href="/" class="nav-brand">
    <svg width="32" height="32" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg">
      <rect width="32" height="32" rx="8" fill="#1a56db"/>
      <path d="M8 22L12 14L16 18L20 10L24 16" stroke="#fff" stroke-width="2.5"
        stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="12" cy="14" r="2" fill="#93c5fd"/>
      <circle cx="20" cy="10" r="2" fill="#93c5fd"/>
    </svg>
    <span class="brand-text">QuantStock</span>
  </a>
  <div class="nav-links">{links_html}</div>
</nav>"""


def _page_wrap_start(title: str) -> str:
    """页面头部模板：DOCTYPE + style + nav + page-wrap 开始。"""
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — QuantStock</title>
<style>{_SHARED_CSS}</style></head><body>
{_build_nav("")}
<div class="page-wrap">"""


_PAGE_FOOTER = "</div>\n</body></html>"

_SHARED_CSS = """
* { margin:0; padding:0; box-sizing:border-box; }
body { font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",
  "Microsoft YaHei",sans-serif;
  background:#f8fafc; color:#1e293b; padding:0 0 3rem 0; min-height:100vh; }
/* 导航栏 */
.main-nav { background:#fff; border-bottom:1px solid #e2e8f0;
  padding:0 2rem; display:flex; align-items:center; height:56px;
  position:sticky; top:0; z-index:50;
  box-shadow:0 1px 3px rgba(0,0,0,0.04); }
.nav-brand { display:flex; align-items:center; gap:0.6rem;
  text-decoration:none; margin-right:2.5rem; }
.brand-text { font-size:1.05rem; font-weight:700; color:#1e40af;
  letter-spacing:-0.02em; }
.nav-links { display:flex; align-items:center; gap:0.25rem; }
.nav-link { padding:0.4rem 0.75rem; border-radius:6px; font-size:0.85rem;
  font-weight:500; text-decoration:none; color:#64748b;
  transition:all 0.15s; white-space:nowrap; }
.nav-link:hover { background:#f1f5f9; color:#1e40af; text-decoration:none; }
.nav-link.active { background:#eff6ff; color:#1d4ed8; font-weight:600; }
/* 主内容区 */
.page-wrap { max-width:1200px; margin:0 auto; padding:1.5rem 2rem 3rem; }
/* 兼容旧页面：body padding 替代 page-wrap */
@media (min-width: 768px) {
  body > .card, body > h1, body > h2, body > .metrics,
  body > .page-help, body > .next-step, body > div:not(.main-nav),
  body > .pager, body > p, body > table, body > form,
  body > ul, body > ol, body > a.btn, body > span, body > .alert,
  body > .grid, body > style, body > script {
    max-width: 1200px;
    margin-left: auto;
    margin-right: auto;
  }
}
h1 { color:#0f172a; font-size:1.35rem; margin-bottom:1.25rem; font-weight:700;
  letter-spacing:-0.01em; }
h2 { color:#1e293b; font-size:1.1rem; margin-bottom:0.75rem; font-weight:600; }
h3 { color:#334155; font-size:1rem; margin-bottom:0.5rem; font-weight:600; }
/* 卡片 */
.card { background:#fff; border:1px solid #e2e8f0; border-radius:10px;
  padding:1.5rem; margin-bottom:1rem;
  box-shadow:0 1px 2px rgba(0,0,0,0.03), 0 1px 3px rgba(0,0,0,0.02); }
/* 表单 */
label { display:block; margin-bottom:0.25rem; color:#64748b; font-size:0.82rem;
  font-weight:500; }
select,input[type=text],input[type=date],input[type=number] {
  width:100%; padding:0.5rem 0.75rem; background:#fff; color:#1e293b;
  border:1px solid #cbd5e1; border-radius:8px; font-size:0.88rem;
  transition:all 0.15s; }
select:focus,input:focus { border-color:#3b82f6; outline:none;
  box-shadow:0 0 0 3px rgba(59,130,246,0.1); }
/* 按钮 */
button,.btn { background:#1d4ed8; color:#fff; border:none;
  padding:0.5rem 1.25rem; border-radius:8px; cursor:pointer; font-size:0.85rem;
  font-weight:500; transition:all 0.15s;
  box-shadow:0 1px 2px rgba(29,78,216,0.2); }
button:hover,.btn:hover { background:#2563eb;
  box-shadow:0 2px 4px rgba(29,78,216,0.3); text-decoration:none; }
.btn-secondary { background:#fff; color:#475569; border:1px solid #cbd5e1;
  box-shadow:none; }
.btn-secondary:hover { background:#f8fafc; border-color:#94a3b8;
  box-shadow:none; }
.btn-danger { background:#dc2626; box-shadow:0 1px 2px rgba(220,38,38,0.2); }
.btn-danger:hover { background:#ef4444; }
/* 网格 */
.grid { display:grid; grid-template-columns:1fr 1fr 1fr 1fr; gap:1rem; }
.metrics { display:grid; grid-template-columns:repeat(4,1fr); gap:0.75rem; }
.metric { text-align:center; padding:1rem 0.75rem; background:#f8fafc;
  border-radius:8px; border:1px solid #e2e8f0; }
.metric .value { font-size:1.35rem; font-weight:700; color:#0f172a; }
.metric .label { font-size:0.75rem; color:#64748b; margin-top:0.15rem;
  font-weight:500; }
/* 表格 */
canvas { width:100%; height:300px; }
table { width:100%; border-collapse:collapse;
  border:1px solid #e2e8f0; border-radius:8px; overflow:hidden; }
th { padding:0.55rem 0.75rem; text-align:left;
  border-bottom:2px solid #e2e8f0; font-size:0.75rem;
  font-weight:600; color:#64748b; text-transform:uppercase;
  letter-spacing:0.03em; }
td { padding:0.5rem 0.75rem; border-bottom:1px solid #f1f5f9;
  font-size:0.85rem; color:#334155; }
tbody tr:hover td { background:#f8fafc; }
a { color:#2563eb; text-decoration:none; }
a:hover { color:#1d4ed8; text-decoration:underline; }
/* 状态色 */
.positive { color:#16a34a; }
.negative { color:#dc2626; }
.text-muted { color:#94a3b8; font-size:0.8rem; }
.text-sm { font-size:0.8rem; }
/* 提示框 */
.alert { padding:0.75rem 1rem; border-radius:8px; margin-bottom:1rem;
  font-size:0.85rem; display:flex; align-items:center; gap:0.5rem; }
.alert-success { background:#f0fdf4; border:1px solid #bbf7d0; color:#16a34a; }
.alert-error { background:#fef2f2; border:1px solid #fecaca; color:#dc2626; }
.alert-info { background:#eff6ff; border:1px solid #bfdbfe; color:#1d4ed8; }
/* 帮助区 */
.page-help { background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px;
  padding:1.2rem 1.5rem; margin-top:1.5rem; color:#64748b; font-size:0.83rem;
  line-height:1.7; }
.page-help h4 { color:#334155; font-size:0.88rem; font-weight:600; margin-bottom:0.5rem; }
.page-help ol,.page-help ul { padding-left:1.5rem; }
.page-help li { margin-bottom:0.25rem; }
/* 可搜索下拉框 */
.search-select { position:relative; }
.ss-input { width:100%; padding:0.5rem 0.75rem; background:#fff; color:#1e293b;
  border:1px solid #cbd5e1; border-radius:8px; font-size:0.88rem; }
.ss-input:focus { border-color:#3b82f6; outline:none;
  box-shadow:0 0 0 3px rgba(59,130,246,0.1); }
.ss-dropdown { position:absolute; top:100%; left:0; right:0; z-index:100;
  background:#fff; border:1px solid #e2e8f0; border-radius:8px;
  max-height:220px; overflow-y:auto; display:none;
  box-shadow:0 4px 16px rgba(0,0,0,0.08); margin-top:4px; }
.ss-opt { padding:0.45rem 0.75rem; cursor:pointer; font-size:0.85rem;
  color:#334155; }
.ss-opt:hover { background:#eff6ff; }
.ss-opt.active { background:#dbeafe; }
.ss-empty { padding:0.5rem 0.75rem; color:#94a3b8; font-size:0.82rem; }
/* 下一步指引 */
.next-step { background:linear-gradient(135deg,#eff6ff,#f0f9ff);
  border:1px solid #bfdbfe; border-radius:10px;
  padding:0.75rem 1.2rem; margin-top:0.75rem; display:flex;
  align-items:center; gap:0.5rem; font-size:0.88rem; }
.next-step .arrow { color:#1d4ed8; font-size:1.1rem; font-weight:700; }
.next-step a { color:#1d4ed8; font-weight:600; }
/* 分页 */
.pager { display:flex; align-items:center; gap:0.3rem; margin-top:0.6rem;
  flex-wrap:wrap; }
.pager button { background:#fff; border:1px solid #e2e8f0; border-radius:6px;
  padding:0.3rem 0.65rem; cursor:pointer; font-size:0.8rem; color:#475569;
  box-shadow:none; }
.pager button:hover { background:#f1f5f9; }
.pager button.active { background:#1d4ed8; color:#fff; border-color:#1d4ed8; }
.pager button:disabled { opacity:0.4; cursor:default; }
.pager .pager-info { color:#64748b; font-size:0.8rem; margin-left:0.5rem; }
/* 删除按钮 */
.btn-del { background:none; border:none; color:#94a3b8; cursor:pointer;
  font-size:0.85rem; padding:0.2rem 0.5rem; border-radius:4px;
  box-shadow:none; }
.btn-del:hover { color:#dc2626; background:#fef2f2; }
/* 信号页面专用 */
.regime-card { display:flex; align-items:center; gap:1rem; padding:1.25rem 1.5rem; }
.regime-icon { width:48px; height:48px; border-radius:12px; display:flex;
  align-items:center; justify-content:center; font-size:1.5rem; color:#fff; }
.regime-bullish .regime-icon { background:#16a34a; }
.regime-bearish .regime-icon { background:#dc2626; }
.regime-ranging .regime-icon { background:#64748b; }
.regime-info h2 { margin:0 0 0.15rem; font-size:1.1rem; }
.status-badge { display:inline-flex; align-items:center; gap:0.25rem;
  padding:0.15rem 0.55rem; border-radius:20px; font-size:0.78rem; font-weight:500; }
.status-safe { background:#f0fdf4; color:#16a34a; }
.status-warning { background:#fffbeb; color:#d97706; }
.status-danger { background:#fef2f2; color:#dc2626; }
.score-bar { height:6px; background:#e5e7eb; border-radius:3px; overflow:hidden;
  min-width:60px; }
.score-fill { height:100%; border-radius:3px;
  background:linear-gradient(90deg,#3b82f6,#1d4ed8); }
.section-header { display:flex; align-items:center; gap:0.5rem;
  margin-bottom:0.75rem; }
.section-header .icon { font-size:1.1rem; }
.empty-state { text-align:center; padding:2.5rem 1rem; color:#94a3b8; }
.empty-state p { margin-top:0.5rem; font-size:0.88rem; }
/* 首页功能导航卡片 */
.nav-feature { display:flex; flex-direction:column; align-items:center;
  padding:0.8rem 0.5rem; border:1px solid #e2e8f0; border-radius:8px;
  text-decoration:none; transition:all 0.15s; gap:0.25rem; }
.nav-feature:hover { border-color:#93c5fd; background:#eff6ff;
  text-decoration:none; }
.nav-feature b { color:#1e293b; font-size:0.92rem; }
.nav-feature span { color:#64748b; font-size:0.78rem; }
/* 策略参数网格 */
.strat-params { display:grid; grid-template-columns:1fr 1fr 1fr 1fr; gap:0.6rem; }
"""

_SEARCH_SELECT_JS = """
<script>
document.addEventListener('DOMContentLoaded', function() {
  /* 可搜索下拉框 */
  document.querySelectorAll('.search-select').forEach(function(ss) {
    var input = ss.querySelector('.ss-input');
    var hidden = ss.querySelector('input[type=hidden]');
    var dropdown = ss.querySelector('.ss-dropdown');
    var opts = ss.querySelectorAll('.ss-opt');
    if (!input || !hidden || !dropdown) return;

    input.addEventListener('focus', function() { showAndFilter(); });
    input.addEventListener('input', function() { showAndFilter(); });

    function showAndFilter() {
      var q = input.value.toLowerCase().trim();
      var any = false;
      opts.forEach(function(opt) {
        var text = opt.textContent.toLowerCase();
        var val = (opt.getAttribute('data-v') || '').toLowerCase();
        var match = !q || text.indexOf(q) >= 0 || val.indexOf(q) >= 0;
        opt.style.display = match ? '' : 'none';
        if (match) any = true;
      });
      var emptyEl = dropdown.querySelector('.ss-empty');
      if (emptyEl) emptyEl.style.display = any ? 'none' : '';
      dropdown.style.display = 'block';
    }

    opts.forEach(function(opt) {
      opt.addEventListener('mousedown', function(e) {
        e.preventDefault();
        input.value = opt.textContent.trim();
        hidden.value = opt.getAttribute('data-v');
        dropdown.style.display = 'none';
      });
    });

    document.addEventListener('click', function(e) {
      if (!ss.contains(e.target)) dropdown.style.display = 'none';
    });
  });

  /* 分页 */
  document.querySelectorAll('[data-paginate]').forEach(function(tbody) {
    var perPage = parseInt(tbody.getAttribute('data-paginate')) || 20;
    var rows = Array.from(tbody.querySelectorAll('tr'));
    var total = rows.length;
    if (total <= perPage) return;
    var pages = Math.ceil(total / perPage);
    var currentPage = 1;

    var pager = document.createElement('div');
    pager.className = 'pager';
    tbody.parentNode.parentNode.appendChild(pager);

    function showPage(page) {
      page = Math.max(1, Math.min(page, pages));
      currentPage = page;
      rows.forEach(function(r, i) {
        r.style.display = (i >= (page - 1) * perPage && i < page * perPage) ? '' : 'none';
      });
      renderPager();
    }

    function renderPager() {
      var parts = [];
      parts.push('<button ' + (currentPage <= 1 ? 'disabled' : '') + ' data-pg="' + (currentPage - 1) + '">&laquo; 上一页</button>');
      var s = Math.max(1, currentPage - 2);
      var e = Math.min(pages, s + 4);
      if (e - s < 4) s = Math.max(1, e - 4);
      for (var i = s; i <= e; i++) {
        parts.push('<button class="' + (i === currentPage ? 'active' : '') + '" data-pg="' + i + '">' + i + '</button>');
      }
      parts.push('<button ' + (currentPage >= pages ? 'disabled' : '') + ' data-pg="' + (currentPage + 1) + '">下一页 &raquo;</button>');
      parts.push('<span class="pager-info">共 ' + total + ' 条，第 ' + currentPage + '/' + pages + ' 页</span>');
      pager.innerHTML = parts.join('');
    }

    pager.addEventListener('click', function(ev) {
      var btn = ev.target.closest('button');
      if (!btn || btn.disabled) return;
      var pg = parseInt(btn.getAttribute('data-pg'));
      if (pg) showPage(pg);
    });

    showPage(1);
  });
});
</script>
"""


def _build_search_select(
    name: str,
    options: list[tuple[str, str]],
    selected: str = "",
    placeholder: str = "输入代码搜索...",
) -> str:
    """构建可搜索下拉框。

    Args:
        name: 表单字段名（hidden input 的 name）。
        options: [(value, label), ...] 列表。
        selected: 当前选中值。
        placeholder: 输入框提示文字。
    """
    selected_label = ""
    opts_html = ""
    for val, label in options:
        if val == selected:
            selected_label = label
        opts_html += f'<div class="ss-opt" data-v="{val}">{label}</div>'

    if not opts_html:
        opts_html = '<div class="ss-empty">暂无数据</div>'

    return (
        f'<div class="search-select">'
        f'<input type="text" class="ss-input" placeholder="{placeholder}" '
        f'value="{selected_label}" autocomplete="off">'
        f'<input type="hidden" name="{name}" value="{selected}">'
        f'<div class="ss-dropdown">{opts_html}</div>'
        f"</div>"
    )
