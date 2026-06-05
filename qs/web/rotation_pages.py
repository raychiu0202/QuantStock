"""ML 截面训练 + 轮动回测页面。

路由: /rotation

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

import time
from datetime import date

from fastapi import APIRouter, Form
from fastapi.responses import HTMLResponse

from qs.web.nav import _SHARED_CSS, _build_nav

router = APIRouter()

# 因子英文名 → 中文描述
_FACTOR_CN: dict[str, str] = {
    "momentum_20d": "20日动量",
    "momentum_60d": "60日动量",
    "momentum_120d": "120日动量",
    "reversal_5d": "5日反转",
    "hist_volatility_20d": "历史波动率",
    "atr_ratio_14d": "ATR比率",
    "volume_ratio_20d": "量比",
    "turnover_proxy_20d": "换手率代理",
    "volume_price_div_20d": "量价背离",
    "rsi_14d": "RSI",
    "boll_pos_20d": "布林带位置",
    "roc_12d": "ROC",
    "liquidity_20d": "流动性",
    "price_level": "价格水平",
}

_PAGE_HELP = """
<div class="page-help">
<h4>这个页面解决什么问题</h4>
<p><b>整个系统最有价值的功能。</b>回答一个核心问题：能不能用机器学习从几百只股票里
自动选出最可能涨的 Top-10，定期换仓，长期跑赢大盘？这个页面模拟这个过程。</p>
<h4>结果怎么看 — 训练</h4>
<ul>
<li><b>R²</b>：模型预测能力，0.1~0.3 算正常（金融数据噪声大，不会太高）</li>
<li><b>Top-10 推荐</b>：模型当前最看好的 10 只股票，得分越高越看好</li>
<li><b>特征重要性</b>：哪些因子对选股决策最有影响</li>
</ul>
<h4>结果怎么看 — 回测</h4>
<ul>
<li><b>评级</b>：A/B 策略可行，C/D 效果不好（可换股票池或参数重试）</li>
<li><b>总收益率</b>：整个区间赚了还是亏了</li>
<li><b>最大回撤</b>：最惨的时候亏了多少（做好心理准备）</li>
<li><b>夏普比率</b>：> 1 不错，> 2 很好</li>
<li><b>权益曲线</b>：账户金额随时间的变化，稳步上升好</li>
</ul>
<h4>使用说明</h4>
<ol>
<li>确保股票池因子数据已计算（「数据管理」批量下载 + 计算因子）</li>
<li><b>第一步：训练</b> — 选股票池和模型类型，点击训练（10~30 秒）</li>
<li><b>第二步：回测</b> — 设置日期和持仓参数，建议开启 Walk-forward（更真实）</li>
</ol>
<p><b>Walk-forward</b>：每个调仓日只用当时已有的数据重新训练，避免"偷看未来"。
结果比预训练模式更真实，但收益率通常更低。推荐使用。</p>
</div>
"""


def _count_factor_symbols() -> int:
    """统计有因子数据的标的数。"""
    from qs.storage.paths import StoragePath

    paths = StoragePath()
    if not paths.factors_dir.exists():
        return 0
    return len(list(paths.factors_dir.glob("*_factors.parquet")))


# ---------------------------------------------------------------------------
# 主页面
# ---------------------------------------------------------------------------


@router.get("/rotation", response_class=HTMLResponse)
async def rotation_page() -> str:
    """轮动回测主页——训练 + 回测表单。"""
    n_factor_syms = _count_factor_symbols()
    nav = _build_nav("/rotation")

    ready_note = (
        f"当前 {n_factor_syms} 只标的有因子数据"
        if n_factor_syms > 0
        else "暂无因子数据，请先到数据管理页面下载并计算因子"
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>轮动回测 — qs</title>
<style>{_SHARED_CSS}</style></head><body>
{nav}
<p class="text-muted">{ready_note}</p>

<div class="card">
<h2>训练截面模型</h2>
<form action="/rotation/train" method="post">
<div class="grid">
  <div><label>股票池</label>
    <select name="universe">
      <option value="hs300">沪深300</option>
      <option value="zz500">中证500</option>
    </select></div>
  <div><label>模型类型</label>
    <select name="model_type">
      <option value="lightgbm">LightGBM</option>
      <option value="xgboost">XGBoost</option>
    </select></div>
  <div><label>前瞻收益天数</label>
    <input type="number" name="forward_period" value="20"></div>
  <div><label>&nbsp;</label>
    <button type="submit">训练模型</button></div>
</div></form>
<p class="text-muted" style="margin-top:0.5rem">
  训练需要加载全部因子数据，约需 10~30 秒。</p>
</div>

<div class="card">
<h2>轮动回测</h2>
<form action="/rotation/backtest" method="post">
<div class="grid">
  <div><label>股票池</label>
    <select name="universe">
      <option value="hs300">沪深300</option>
      <option value="zz500">中证500</option>
    </select></div>
  <div><label>起始日期</label>
    <input type="date" name="start" value="2024-01-01"></div>
  <div><label>结束日期</label>
    <input type="date" name="end" value="2025-12-31"></div>
  <div><label>持仓数量</label>
    <input type="number" name="n_stocks" value="10" min="1" max="50"></div>
</div>
<div class="grid" style="margin-top:0.8rem">
  <div><label>再平衡天数</label>
    <input type="number" name="rebalance_days" value="20" min="5"></div>
  <div><label>初始资金（万）</label>
    <input type="number" name="cash_wan" value="100"></div>
  <div><label>Walk-forward 模式</label>
    <select name="walk_forward">
      <option value="true">开启（推荐，无前视偏差）</option>
      <option value="false">关闭（预训练，速度更快）</option>
    </select></div>
  <div><label>训练窗口（天）</label>
    <input type="number" name="train_window" value="120" min="20"></div>
</div>
<div style="margin-top:0.8rem">
  <button type="submit">运行回测</button>
</div>
</form>
<p class="text-muted" style="margin-top:0.5rem">
  Walk-forward 模式每个再平衡日重新训练，300 只股票约需 1~5 分钟。</p>
</div>

{_PAGE_HELP}
</body></html>"""


# ---------------------------------------------------------------------------
# 训练
# ---------------------------------------------------------------------------


@router.post("/rotation/train", response_class=HTMLResponse)
async def rotation_train(
    universe: str = Form("hs300"),
    model_type: str = Form("lightgbm"),
    forward_period: int = Form(20),
) -> str:
    """执行截面训练并展示结果。"""
    from qs.factor.pipeline import FactorPipeline
    from qs.factor.store import FactorStore
    from qs.market.universe import HS300, ZZ500
    from qs.ml.cross_sectional_trainer import CrossSectionalTrainer
    from qs.ml.types import MLConfig, ModelType
    from qs.storage.paths import StoragePath

    nav = _build_nav("/rotation")
    t0 = time.time()

    # 确定标的
    factory = {"hs300": HS300, "zz500": ZZ500}.get(universe, HS300)
    uv = factory()
    sym_list = [str(s) for s in uv.symbols()]

    # 加载因子数据
    paths = StoragePath()
    store = FactorStore(paths.factors_dir)
    pipeline = FactorPipeline(store)
    panel = pipeline.load_panel(sym_list, "day", forward_period=forward_period)

    if panel.n_rows == 0:
        return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>训练失败 — qs</title><style>{_SHARED_CSS}</style></head><body>
{nav}
<div class="alert alert-error">无可用因子数据。请先到数据管理页面批量下载并计算因子。</div>
<a href="/rotation" class="btn btn-secondary">返回</a>
</body></html>"""

    # 训练
    mt = ModelType.LIGHTGBM if model_type == "lightgbm" else ModelType.XGBOOST
    cfg = MLConfig(
        model_type=mt,
        feature_columns=panel.factor_names,
        target_column="forward_return",
        n_estimators=100,
        learning_rate=0.05,
    )
    trainer = CrossSectionalTrainer(cfg)
    train_result = trainer.train(panel.df)
    elapsed = time.time() - t0

    # Top-N 选股
    scores = trainer.score(panel.df, top_n=10)
    score_rows = ""
    for i, sc in enumerate(scores, 1):
        score_rows += f"<tr><td>{i}</td><td>{sc.symbol}</td><td>{sc.score:.4f}</td></tr>"

    # 特征重要性（从训练结果中获取）
    importance = train_result.feature_importance
    imp_rows = ""
    if importance:
        for name, imp in sorted(importance.items(), key=lambda x: -x[1])[:10]:
            cn = _FACTOR_CN.get(name, name)
            imp_rows += f"<tr><td>{cn}<br><span class='text-muted'>{name}</span></td><td>{imp:.4f}</td></tr>"

    # R² 解读
    val_score = train_result.val_score
    if val_score > 0.1:
        r2_note = "模型效果不错，预测力较强"
    elif val_score > 0:
        r2_note = "模型有一定预测力，金融数据噪声大，这个水平正常"
    else:
        r2_note = "模型预测力弱，金融数据噪声大，这是正常的——回测结果更重要"

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>训练结果 — qs</title><style>{_SHARED_CSS}</style></head><body>
{nav}

<div class="alert alert-success">
训练完成：{panel.n_symbols} 只股票, {panel.n_dates} 天, 耗时 {elapsed:.1f}s
</div>

<div class="card metrics">
  <div class="metric"><div class="value">{train_result.train_score:.4f}</div><div class="label">训练 R²</div></div>
  <div class="metric"><div class="value">{train_result.val_score:.4f}</div><div class="label">验证 R²</div></div>
  <div class="metric"><div class="value">{train_result.test_score:.4f}</div><div class="label">测试 R²</div></div>
</div>
<p class="text-muted" style="margin-top:-0.5rem;margin-bottom:1rem">R² = 模型预测准确度。{r2_note}</p>

<div class="grid">
<div class="card">
<h3>Top-10 推荐（模型最看好的 10 只股票）</h3>
<table><tr><th>#</th><th>标的</th><th>得分</th></tr>
{score_rows}</table>
</div>
<div class="card">
<h3>特征重要性 Top-10（哪些因子对选股最有用）</h3>
<table><tr><th>因子</th><th>重要性</th></tr>
{imp_rows}</table>
</div>
</div>

<div style="margin-top:1rem">
<a href="/rotation" class="btn btn-secondary">返回</a>
<a href="/rotation/backtest-form?universe={universe}" class="btn"
   style="margin-left:0.5rem">直接回测</a>
</div>
{_PAGE_HELP}
</body></html>"""


# ---------------------------------------------------------------------------
# 回测
# ---------------------------------------------------------------------------


@router.post("/rotation/backtest", response_class=HTMLResponse)
async def rotation_backtest(
    universe: str = Form("hs300"),
    start: str = Form("2024-01-01"),
    end: str = Form("2025-12-31"),
    n_stocks: int = Form(10),
    rebalance_days: int = Form(20),
    cash_wan: float = Form(100),
    walk_forward: str = Form("true"),
    train_window: int = Form(120),
) -> str:
    """执行轮动回测并展示结果。"""
    from qs.backtest.cross_sectional_engine import CrossSectionalEngine
    from qs.factor.pipeline import FactorPipeline
    from qs.factor.store import FactorStore
    from qs.market.universe import HS300, ZZ500
    from qs.ml.cross_sectional_trainer import CrossSectionalTrainer
    from qs.ml.types import MLConfig, ModelType
    from qs.storage.paths import StoragePath

    nav = _build_nav("/rotation")
    t0 = time.time()
    wf = walk_forward == "true"
    initial_cash = cash_wan * 10_000

    # 确定标的
    factory = {"hs300": HS300, "zz500": ZZ500}.get(universe, HS300)
    uv = factory()
    sym_list = [str(s) for s in uv.symbols()]

    # 加载因子数据
    paths = StoragePath()
    store = FactorStore(paths.factors_dir)
    pipeline = FactorPipeline(store)
    panel = pipeline.load_panel(sym_list, "day", forward_period=20, include_close=True)

    if panel.n_rows == 0:
        return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>回测失败 — qs</title><style>{_SHARED_CSS}</style></head><body>
{nav}
<div class="alert alert-error">无可用因子数据。请先到数据管理页面批量下载并计算因子。</div>
<a href="/rotation" class="btn btn-secondary">返回</a>
</body></html>"""

    # 训练模型
    cfg = MLConfig(
        model_type=ModelType.LIGHTGBM,
        feature_columns=panel.factor_names,
        target_column="forward_return",
        n_estimators=100,
        learning_rate=0.05,
    )
    trainer = CrossSectionalTrainer(cfg)
    if not wf:
        trainer.train(panel.df)

    # 运行回测
    engine = CrossSectionalEngine(
        panel_df=panel.df,
        trainer=trainer,
        n_stocks=n_stocks,
        rebalance_days=rebalance_days,
        initial_cash=initial_cash,
        walk_forward=wf,
        train_window=train_window,
    )
    result = engine.run(
        start_date=date.fromisoformat(start),
        end_date=date.fromisoformat(end),
    )
    elapsed = time.time() - t0

    # 评级颜色
    grade_colors = {"A": "#16a34a", "B": "#eab308", "C": "#f97316", "D": "#dc2626"}
    gc = grade_colors.get(result.grade, "#888")

    # 收益颜色
    ret_color = "#16a34a" if result.total_return > 0 else "#dc2626"
    ann_color = "#16a34a" if result.annual_return > 0 else "#dc2626"

    # 权益曲线 JS
    equity_js = _build_equity_chart_js(result)

    # 回测结果解读
    dd_note = (
        "风险可控"
        if result.max_drawdown < 0.2
        else "风险较大，最惨时亏了近两成"
        if result.max_drawdown < 0.3
        else "风险很大，最多亏了三成以上"
    )
    sharpe_note = (
        "很好"
        if result.sharpe_ratio > 2
        else "不错"
        if result.sharpe_ratio > 1
        else "一般"
        if result.sharpe_ratio > 0
        else "较差"
    )
    result_guide = (
        '<div class="page-help">'
        "<h4>结果解读</h4>"
        f"<ul>"
        f"<li><b>评级 {result.grade}</b>："
        + (
            "A/B 策略可行，值得进一步研究"
            if result.grade in ("A", "B")
            else "C/D 效果不好，可换股票池、调参数或换日期重试"
        )
        + "</li>"
        f"<li><b>总收益 {result.total_return:+.2%}</b>：从 {start} 到 {end}，{cash_wan} 万虚拟本金"
        f"{'赚了' if result.total_return > 0 else '亏了'}"
        f" {abs(result.final_equity - initial_cash):,.0f} 元</li>"
        f"<li><b>最大回撤 {result.max_drawdown:.2%}</b>：最惨的时候账户缩水了多少，{dd_note}</li>"
        f"<li><b>夏普比率 {result.sharpe_ratio:.2f}</b>：每承担 1 份风险换来多少收益，{sharpe_note}</li>"
        f"<li><b>权益曲线</b>：账户金额随时间的变化。稳步上升好，大起大落不好</li>"
        f"<li>共调仓 {result.n_rebalances} 次，产生 {result.n_trades} 笔交易</li>"
        "</ul>"
        f"<p>{'Walk-forward 模式结果更真实（没用未来数据）。' if wf else '预训练模式结果可能虚高（用了未来数据），建议用 Walk-forward 模式重跑。'}</p>"
        "</div>"
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>回测结果 — qs</title>
<style>{_SHARED_CSS}</style></head><body>
{nav}

<div class="alert alert-info">
Top-{n_stocks} 等权轮动 | 每 {rebalance_days} 天调仓 |
{start} ~ {end} | 耗时 {elapsed:.1f}s
</div>

<div class="metrics">
  <div class="metric">
    <div class="value" style="color:{gc}">{result.grade}</div>
    <div class="label">评级</div></div>
  <div class="metric">
    <div class="value" style="color:{ret_color}">{result.total_return:+.2%}</div>
    <div class="label">总收益率</div></div>
  <div class="metric">
    <div class="value" style="color:{ann_color}">{result.annual_return:+.2%}</div>
    <div class="label">年化收益</div></div>
  <div class="metric">
    <div class="value">{result.final_equity:,.0f}</div>
    <div class="label">最终权益（元）</div></div>
</div>

<div class="grid">
  <div class="metric">
    <div class="value">{result.max_drawdown:.2%}</div>
    <div class="label">最大回撤</div></div>
  <div class="metric">
    <div class="value">{result.sharpe_ratio:.2f}</div>
    <div class="label">夏普比率</div></div>
  <div class="metric">
    <div class="value">{result.n_rebalances}</div>
    <div class="label">调仓次数</div></div>
  <div class="metric">
    <div class="value">{result.n_trades}</div>
    <div class="label">交易笔数</div></div>
</div>

{result_guide}

<div class="card">
<h3>权益曲线（账户金额随时间的变化）</h3>
<canvas id="chart"></canvas>
</div>

{equity_js}

<div style="margin-top:1rem">
<a href="/rotation" class="btn btn-secondary">返回</a>
</div>
</body></html>"""


def _build_equity_chart_js(result: object) -> str:
    """构建权益曲线 Canvas JS。"""
    import pandas as pd

    eq_df: pd.DataFrame = getattr(result, "equity_curve", pd.DataFrame())
    if eq_df.empty:
        return ""

    dates = eq_df["date"].tolist()
    equities = eq_df["equity"].tolist()
    points = ",".join(
        f"{{d:'{str(d)[:10]}',e:{v:.0f}}}" for d, v in zip(dates, equities, strict=False)
    )

    initial = equities[0] if equities else 1
    final = equities[-1] if equities else 1
    color = "#16a34a" if final >= initial else "#dc2626"

    return f"""
<script>
const data = [{points}];
const canvas = document.getElementById("chart");
if (canvas && data.length) {{
const ctx = canvas.getContext("2d");
canvas.width = canvas.offsetWidth * 2;
canvas.height = 600;
const w = canvas.width, h = canvas.height, pad = 80;
const vals = data.map(d => d.e);
const mn = Math.min(...vals), mx = Math.max(...vals);
const rng = mx - mn || 1;
// 网格线
ctx.strokeStyle = "#e5e7eb"; ctx.lineWidth = 1;
for (let i = 0; i <= 4; i++) {{
  const y = pad + (i / 4) * (h - 2 * pad);
  ctx.beginPath(); ctx.moveTo(pad, y); ctx.lineTo(w - pad, y); ctx.stroke();
}}
// 曲线
ctx.strokeStyle = "{color}"; ctx.lineWidth = 3;
ctx.beginPath();
data.forEach((d, i) => {{
  const x = pad + (i / (data.length - 1)) * (w - 2 * pad);
  const y = h - pad - ((d.e - mn) / rng) * (h - 2 * pad);
  i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
}});
ctx.stroke();
// 轴标签
ctx.fillStyle = "#6b7280"; ctx.font = "20px sans-serif";
ctx.fillText(mx.toFixed(0), 10, pad + 15);
ctx.fillText(mn.toFixed(0), 10, h - pad);
}}
</script>"""
