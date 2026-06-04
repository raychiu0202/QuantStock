"""ML CLI 命令 — qs ml train / qs ml predict / qs ml backtest。

依赖约束：execution 可依赖所有模块。
"""

from __future__ import annotations

import click

from qs.commons.types import Symbol

__all__ = ["ml"]


@click.group("ml")
def ml() -> None:
    """ML 选股模型训练与预测。"""


@ml.command("train")
@click.option("--symbol", required=True, help="标的代码")
@click.option("--timeframe", default="day", help="K 线周期（默认 day）")
@click.option("--model", "model_type", default="lightgbm", help="模型类型: lightgbm / xgboost")
@click.option("--forward-period", default=20, type=int, help="前瞻收益窗口（默认 20）")
@click.option("--n-estimators", default=200, type=int, help="最大树数量（默认 200）")
@click.option("--lr", default=0.05, type=float, help="学习率（默认 0.05）")
@click.option("--output", "model_path", default=None, type=click.Path(), help="模型保存路径")
@click.option("--track", is_flag=True, help="是否用 MLflow 追踪实验")
def train(
    symbol: str,
    timeframe: str,
    model_type: str,
    forward_period: int,
    n_estimators: int,
    lr: float,
    model_path: str | None,
    track: bool,
) -> None:
    """训练 ML 选股模型。"""
    from pathlib import Path

    from qs.factor.store import FactorStore
    from qs.ml.dataset import DatasetBuilder
    from qs.ml.trainer import MLTrainer
    from qs.ml.types import MLConfig, ModelType
    from qs.storage.paths import StoragePath

    sym = Symbol(symbol)
    paths = StoragePath()

    # 确定模型类型
    mt = ModelType.LIGHTGBM if model_type == "lightgbm" else ModelType.XGBOOST

    # 加载因子数据
    fs = FactorStore(paths.factors_dir)
    if not fs.exists(sym, timeframe):
        raise click.ClickException(f"因子数据不存在，请先运行 qs factor compute --symbol {symbol}")
    df = fs.load(sym, timeframe)

    # 识别因子列
    ohlcv_cols = {"date", "open", "high", "low", "close", "volume", "amount"}
    factor_cols = [c for c in df.columns if c not in ohlcv_cols]

    click.echo(f"训练 {mt.value} 模型: {len(factor_cols)} 个特征, {len(df)} 条数据")

    # 构建数据集
    cfg = MLConfig(
        model_type=mt,
        feature_columns=factor_cols,
        forward_period=forward_period,
        n_estimators=n_estimators,
        learning_rate=lr,
    )
    builder = DatasetBuilder(cfg)
    dataset = builder.prepare(df, binary=False)

    click.echo(f"  训练集: {dataset.n_train}, 验证集: {dataset.n_val}, 测试集: {dataset.n_test}")

    # 训练
    trainer = MLTrainer(cfg)
    result = trainer.train(dataset)

    click.echo(f"  训练 R²: {result.train_score:.4f}")
    click.echo(f"  验证 R²: {result.val_score:.4f}")
    click.echo(f"  测试 R²: {result.test_score:.4f}")

    # 保存模型
    out = Path(model_path) if model_path else paths.factors_dir / f"{symbol}_{mt.value}.joblib"
    trainer.save(out)
    click.echo(f"模型保存到 {out}")

    # 实验追踪
    if track:
        from qs.ml.tracking import ExperimentTracker

        tracker = ExperimentTracker(f"ml_{symbol}")
        tracker.start_run(run_name=f"{mt.value}_f{forward_period}")
        tracker.log_training_result(result)
        tracker.log_artifact(out)
        tracker.end_run()
        click.echo("实验已记录到 MLflow")


@ml.command("predict")
@click.option("--symbol", required=True, help="标的代码")
@click.option("--timeframe", default="day", help="K 线周期（默认 day）")
@click.option("--model", "model_path", required=True, type=click.Path(), help="模型文件路径")
@click.option("--model-type", default="lightgbm", help="模型类型: lightgbm / xgboost")
@click.option("--top-n", default=10, type=int, help="输出前 N 个预测（默认 10）")
def predict(
    symbol: str,
    timeframe: str,
    model_path: str,
    model_type: str,
    top_n: int,
) -> None:
    """使用训练好的模型预测。"""
    from pathlib import Path

    from qs.factor.store import FactorStore
    from qs.ml.predictor import MLPredictor
    from qs.ml.types import ModelType
    from qs.storage.paths import StoragePath

    sym = Symbol(symbol)
    paths = StoragePath()
    mt = ModelType.LIGHTGBM if model_type == "lightgbm" else ModelType.XGBOOST

    # 加载因子数据
    fs = FactorStore(paths.factors_dir)
    df = fs.load(sym, timeframe)

    ohlcv_cols = {"date", "open", "high", "low", "close", "volume", "amount"}
    factor_cols = [c for c in df.columns if c not in ohlcv_cols]

    # 预测
    predictor = MLPredictor(model_type=mt, feature_cols=factor_cols)
    predictor.load(Path(model_path))
    result = predictor.predict(df)

    click.echo(f"预测完成，共 {len(result.scores)} 条")
    top = result.scores.nlargest(top_n)
    click.echo(f"\n前 {top_n} 预测:")
    for idx, score in top.items():
        i = int(idx)  # type: ignore[call-overload]
        date_val = df["date"].iloc[i] if "date" in df.columns else idx
        click.echo(f"  {date_val}: score={score:.6f}")


@ml.command("backtest")
@click.option("--symbol", required=True, help="标的代码")
@click.option("--start", required=True, help="回测起始日（YYYY-MM-DD）")
@click.option("--end", required=True, help="回测结束日（YYYY-MM-DD）")
@click.option("--model", "model_path", required=True, type=click.Path(), help="模型文件路径")
@click.option("--model-type", default="lightgbm", help="模型类型: lightgbm / xgboost")
@click.option("--buy-threshold", default=0.02, type=float, help="买入阈值（默认 0.02）")
@click.option("--sell-threshold", default=-0.02, type=float, help="卖出阈值（默认 -0.02）")
@click.option("--cash", default=100000.0, type=float, help="初始资金（默认 100000）")
def backtest(
    symbol: str,
    start: str,
    end: str,
    model_path: str,
    model_type: str,
    buy_threshold: float,
    sell_threshold: float,
    cash: float,
) -> None:
    """使用 ML 模型跑回测。"""
    from pathlib import Path

    from qs.ml.types import ModelType
    from qs.strategy.builtin.ml_scoring import MLScoringStrategy

    mt = ModelType.LIGHTGBM if model_type == "lightgbm" else ModelType.XGBOOST

    click.echo(f"ML 回测: {symbol}, 模型={model_path}")

    # 构建策略（验证参数可传入）
    MLScoringStrategy(
        model_path=Path(model_path),
        model_type=mt,
        buy_threshold=buy_threshold,
        sell_threshold=sell_threshold,
    )

    click.echo("注意: ML backtest 需要与因子计算管道配合，此命令为简化演示。")
    click.echo("完整流程: qs factor compute → qs ml train → qs ml backtest")
