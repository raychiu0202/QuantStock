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
<title>qs — A股量化回测系统</title>
<style>{_SHARED_CSS}</style></head><body>
{_build_nav("/")}
{form}
<div class="card" style="color:#888;text-align:center;">
共 {len(symbols)} 只标的数据可用
</div>
<div class="page-help">
<h4>这个系统解决什么问题</h4>
<p>帮你回答一个问题：<b>如果我按某个规则买卖股票，过去几年能赚多少钱？</b>
系统用历史数据模拟交易，告诉你策略是否有效，而不是靠感觉炒股。</p>
<h4>各页面功能</h4>
<ul>
<li><b>首页（本页）</b>：单股回测 — 选一只股票和一个策略，看过去几年的模拟收益</li>
<li><b>对比</b>：同一只股票上跑多个策略，看哪个最好</li>
<li><b>因子</b>：分析哪些指标（如涨跌幅、成交量）对预测股价有用</li>
<li><b>ML选股</b>：用机器学习给单只股票打分（进阶研究）</li>
<li><b>轮动回测</b>：从几百只股票中自动选出 Top-10 轮动持仓（核心功能）</li>
<li><b>行情</b>：查看股票最新报价</li>
<li><b>数据管理</b>：下载数据、计算因子的入口，所有功能的前提</li>
</ul>
<h4>推荐流程</h4>
<ol>
<li>数据管理 → 下载单股数据 → 计算因子</li>
<li>首页 → 回测（看策略表现）</li>
<li>因子 → 分析（看哪些指标有用）</li>
<li>数据管理 → 批量下载沪深300</li>
<li>轮动回测 → 训练模型 → 运行回测（最终目标）</li>
</ol>
</div>
{_SEARCH_SELECT_JS}
</body></html>"""
