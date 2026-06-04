"""统一导航栏 + 共享样式。

所有 Web 页面共用 _build_nav() 生成导航，保持风格一致。

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

__all__ = ["_build_nav", "_SHARED_CSS"]

# 导航项：(路径, 标签)
_NAV_ITEMS = [
    ("/", "首页"),
    ("/backtest", "回测"),
    ("/compare", "对比"),
    ("/factor", "因子"),
    ("/ml", "ML选股"),
    ("/live", "行情"),
    ("/data", "数据管理"),
]


def _build_nav(active: str = "/") -> str:
    """构建统一导航栏 HTML。

    Args:
        active: 当前页面路径（高亮显示）。

    Returns:
        导航栏 HTML 字符串。
    """
    links = []
    for path, label in _NAV_ITEMS:
        color = "#60a5fa" if path == active else "#888"
        links.append(f'<a href="{path}" style="color:{color};margin-right:1rem">{label}</a>')
    links_html = "".join(links)
    return (
        '<nav style="background:#1a1a1a;padding:0.8rem 2rem;'
        'margin:-2rem -2rem 1.5rem -2rem;border-bottom:1px solid #333">'
        f'<a href="/" style="color:#fff;font-weight:600;margin-right:2rem">qs</a>'
        f"{links_html}"
        "</nav>"
    )


_SHARED_CSS = """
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
