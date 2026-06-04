"""ML 选股 Web 页面 — 实验结果 + 股票评分排名。

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse

from qs.storage.paths import StoragePath

__all__ = ["router"]

router = APIRouter(tags=["ml"])

_NAV = """<nav style="background:#1a1a1a;padding:0.8rem 2rem;margin:-2rem -2rem 1.5rem -2rem;border-bottom:1px solid #333">
<a href="/" style="color:#fff;font-weight:600;margin-right:2rem">qs</a>
<a href="/" style="color:#888;margin-right:1rem">首页</a>
<a href="/backtest" style="color:#888;margin-right:1rem">回测</a>
<a href="/compare" style="color:#888;margin-right:1rem">对比</a>
<a href="/factor" style="color:#888;margin-right:1rem">因子</a>
<a href="/ml" style="color:#60a5fa;margin-right:1rem">ML选股</a>
<a href="/live" style="color:#888;margin-right:1rem">行情</a>
</nav>"""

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
table { width:100%; border-collapse:collapse; }
th,td { padding:0.5rem; text-align:left; border-bottom:1px solid #333; font-size:0.9rem; }
th { color:#888; font-weight:400; }
a { color:#60a5fa; text-decoration:none; }
.positive { color:#22c55e; }
.negative { color:#ef4444; }
canvas { width:100%; height:300px; }
.metric { text-align:center; padding:1rem; background:#252525; border-radius:6px; }
.metric .value { font-size:1.5rem; font-weight:600; color:#fff; }
.metric .label { font-size:0.8rem; color:#888; margin-top:0.3rem; }
"""


def _get_saved_models() -> list[dict[str, str]]:
    """获取已保存的模型列表。"""
    paths = StoragePath()
    models = []
    for p in sorted(paths.factors_dir.glob("*.joblib")):
        models.append(
            {
                "name": p.stem,
                "path": str(p),
                "size": f"{p.stat().st_size / 1024:.0f}KB",
            }
        )
    return models


@router.get("/ml", response_class=HTMLResponse)
async def ml_page() -> Any:
    """ML 选股主页。"""
    models = _get_saved_models()

    model_rows = ""
    for m in models:
        model_rows += (
            f"<tr>"
            f"<td>{m['name']}</td>"
            f"<td>{m['size']}</td>"
            f"<td><a href='/ml/score?model={m['name']}'>评分</a></td>"
            f"</tr>"
        )

    symbols = _get_available_factor_symbols()

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ML选股 — qs</title>
<style>{_CSS}</style></head><body>
{_NAV}
<h1>ML 选股</h1>
<div class="card">
<h2>已保存模型</h2>
<table>
<tr><th>模型</th><th>大小</th><th>操作</th></tr>
{model_rows if model_rows else '<tr><td colspan="3" style="text-align:center;color:#888">暂无模型，请先运行 qs ml train</td></tr>'}
</table></div>
<div class="card">
<h2>训练新模型</h2>
<form action="/ml/train-form" method="get">
<div class="grid">
<div><label>标的</label><select name="symbol"><option value="">选择标的</option>{symbols}</select></div>
<div><label>模型类型</label><select name="model_type"><option value="lightgbm">LightGBM</option><option value="xgboost">XGBoost</option></select></div>
<div><label>树数量</label><input name="n_estimators" value="100" type="number"></div>
<div><label>&nbsp;</label><button type="submit">训练</button></div>
</div></form></div>
</body></html>"""


def _get_available_factor_symbols() -> str:
    """获取有因子数据的标的列表（HTML options）。"""
    paths = StoragePath()
    opts = []
    for p in sorted(paths.factors_dir.glob("*_factors.parquet")):
        parts = p.stem.split("_")
        if len(parts) >= 2:
            opts.append(f'<option value="{parts[0]}">{parts[0]}</option>')
    return "".join(opts)


@router.get("/ml/train-form", response_class=HTMLResponse)
async def ml_train_form(
    symbol: str = Query(...),
    model_type: str = Query("lightgbm"),
    n_estimators: int = Query(100),
) -> Any:
    """训练 ML 模型（Web 表单）。"""
    from qs.commons.types import Symbol as Sym
    from qs.factor.store import FactorStore
    from qs.ml.dataset import DatasetBuilder
    from qs.ml.trainer import MLTrainer
    from qs.ml.types import MLConfig, ModelType
    from qs.storage.paths import StoragePath

    paths = StoragePath()
    fs = FactorStore(paths.factors_dir)

    try:
        df = fs.load(Sym(symbol), "day")
    except FileNotFoundError:
        return f"<h2>因子数据不存在: {symbol}</h2><a href='/ml'>返回</a>"

    ohlcv_cols = {
        "date",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "amount",
        "adjust_factor",
    }
    factor_cols = [c for c in df.columns if c not in ohlcv_cols]

    mt = ModelType.LIGHTGBM if model_type == "lightgbm" else ModelType.XGBOOST

    cfg = MLConfig(
        model_type=mt,
        feature_columns=factor_cols,
        n_estimators=n_estimators,
    )

    builder = DatasetBuilder(cfg)
    dataset = builder.prepare(df, binary=False)

    trainer = MLTrainer(cfg)
    result = trainer.train(dataset)

    # 保存模型
    model_path = paths.factors_dir / f"{symbol}_{mt.value}.joblib"
    trainer.save(model_path)

    # 简易评级（基于验证 R²）
    val = result.val_score
    if val > 0.1:
        grade = "A"
    elif val > 0.05:
        grade = "B"
    elif val > 0:
        grade = "C"
    else:
        grade = "D"
    importance_data = ""
    if result.feature_importance:
        items = sorted(result.feature_importance.items(), key=lambda x: x[1], reverse=True)[:10]
        points = [f"{{name:'{k}',value:{v:.4f}}}" for k, v in items]
        importance_data = "[" + ",".join(points) + "]"

    grade_colors = {"A": "#22c55e", "B": "#eab308", "C": "#f97316", "D": "#ef4444"}
    gc = grade_colors.get(grade, "#888")

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>训练结果 — {symbol}</title>
<style>{_CSS}</style></head><body>
{_NAV}
<h1><a href='/ml'>ML</a> — {symbol} ({mt.value})</h1>
<div class="card" style="display:grid;grid-template-columns:repeat(4,1fr);gap:1rem;text-align:center">
<div class="metric"><div class="value" style="color:{gc}">{grade}</div><div class="label">评级</div></div>
<div class="metric"><div class="value">{result.train_score:+.4f}</div><div class="label">训练R²</div></div>
<div class="metric"><div class="value">{result.val_score:+.4f}</div><div class="label">验证R²</div></div>
<div class="metric"><div class="value">{result.test_score:+.4f}</div><div class="label">测试R²</div></div>
</div>
<div class="card">
<h2>特征重要性（Top 10）</h2>
<canvas id="chart"></canvas>
</div>
<script>
const data = {importance_data};
const canvas = document.getElementById("chart");
if (canvas && data.length) {{
const ctx = canvas.getContext("2d");
canvas.width = canvas.offsetWidth * 2;
canvas.height = Math.max(400, data.length * 40 + 80);
const w = canvas.width, h = canvas.height, pad = 160;
const vals = data.map(d => d.value);
const mx = Math.max(...vals);
const bar_h = 30;
const gap = 10;
data.forEach((d, i) => {{
  const y = 40 + i * (bar_h + gap);
  const bar_w = (d.value / mx) * (w - pad - 40);
  ctx.fillStyle = "#2563eb";
  ctx.fillRect(pad, y, bar_w, bar_h);
  ctx.fillStyle = "#888";
  ctx.font = "20px sans-serif";
  ctx.fillText(d.name, 10, y + 22);
  ctx.fillStyle = "#fff";
  ctx.fillText(d.value.toFixed(3), pad + bar_w + 10, y + 22);
}});
}}
</script>
<p style="color:#888;margin-top:1rem;">样本: 训练 {result.n_train} / 验证 {result.n_val} / 测试 {result.n_test}，模型已保存</p>
</body></html>"""


@router.get("/ml/score", response_class=HTMLResponse)
async def ml_score_page(
    model: str = Query(...),
    top_n: int = Query(10),
) -> Any:
    """ML 股票评分排名页面。"""

    from qs.storage.paths import StoragePath

    paths = StoragePath()
    model_path = paths.factors_dir / f"{model}.joblib"

    if not model_path.exists():
        return f"<h2>模型不存在: {model}</h2><a href='/ml'>返回</a>"

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>股票评分 — {model}</title>
<style>{_CSS}</style></head><body>
{_NAV}
<h1><a href='/ml'>ML</a> — {model} 评分</h1>
<div class="card" style="color:#888;text-align:center;">
模型: {model} | Top-{top_n} 推荐
</div>
<div class="card">
<p>完整评分功能需要截面数据（多股 ML 训练）。</p>
<p>请使用 CLI: <code>qs ml train-cross --universe hs300</code></p>
<p style="margin-top:1rem;"><a href='/ml'>返回</a></p>
</div>
</body></html>"""


@router.get("/api/ml/models")
async def api_models() -> dict[str, Any]:
    """API: 已保存模型列表。"""
    return {"models": _get_saved_models()}
