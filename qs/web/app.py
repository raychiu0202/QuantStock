"""FastAPI Web 应用 — 回测结果可视化 + 模拟盘信号推送。

极简界面，展示策略回测结果、对比和实时信号。

启动方式：uv run python -m qs.web.app
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from threading import Thread

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from qs.web.backtest_pages import (
    _build_form,
    _get_available_symbols,
)
from qs.web.backtest_pages import router as _backtest_router
from qs.web.compare_pages import router as _compare_router
from qs.web.dashboard import router as _dashboard_router
from qs.web.data_pages import _load_stock_names as _warm_names
from qs.web.data_pages import router as _data_router
from qs.web.factor_pages import router as _factor_router
from qs.web.live_pages import router as _live_router
from qs.web.ml_pages import router as _ml_router
from qs.web.nav import _SEARCH_SELECT_JS, _SHARED_CSS, _build_nav
from qs.web.rotation_pages import router as _rotation_router
from qs.web.signal_pages import router as _signal_router


@asynccontextmanager
async def _lifespan(app: FastAPI):  # type: ignore[misc]  # noqa: ARG001
    """启动时预热股票名称缓存。"""
    Thread(target=_warm_names, daemon=True).start()
    yield


app = FastAPI(title="qs — A股量化回测系统", lifespan=_lifespan)
app.include_router(_dashboard_router)
app.include_router(_backtest_router)
app.include_router(_compare_router)
app.include_router(_factor_router)
app.include_router(_ml_router)
app.include_router(_rotation_router)
app.include_router(_live_router)
app.include_router(_data_router)
app.include_router(_signal_router)


@app.get("/", response_class=HTMLResponse)
async def index():
    """主页。"""
    symbols = _get_available_symbols()
    form = _build_form(symbols)
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>QuantStock — A股量化交易系统</title>
<style>{_SHARED_CSS}</style></head><body>
{_build_nav("/")}
<div class="page-wrap">
<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:1.25rem">
  <h1 style="margin-bottom:0">单股回测</h1>
  <div class="text-muted">共 {len(symbols)} 只标的可用</div>
</div>
{form}
<div class="card">
  <div class="section-header"><span class="icon">📖</span><h3>功能导航</h3></div>
  <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:0.75rem">
    <a href="/signal" class="nav-feature"><b>趋势交易</b><span>每日操作建议</span></a>
    <a href="/compare" class="nav-feature"><b>对比</b><span>多策略PK</span></a>
    <a href="/factor" class="nav-feature"><b>因子</b><span>指标分析</span></a>
    <a href="/ml" class="nav-feature"><b>ML选股</b><span>机器学习打分</span></a>
    <a href="/rotation" class="nav-feature"><b>轮动</b><span>Top-N持仓</span></a>
    <a href="/data" class="nav-feature"><b>数据</b><span>下载/计算</span></a>
  </div>
</div>
<div class="page-help">
<h4>推荐流程</h4>
<ol>
<li>数据管理 → 下载数据 → 计算因子</li>
<li>首页 → 单股回测（看策略表现）</li>
<li>趋势交易 → 每日操作建议（核心功能）</li>
</ol>
</div>
</div>
{_SEARCH_SELECT_JS}
</body></html>"""
