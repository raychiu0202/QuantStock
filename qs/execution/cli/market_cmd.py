"""CLI 子命令 — 市场状态 + 选股扫描。

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

import click


def register_market_commands(cli: click.Group) -> None:
    """注册市场相关命令到 CLI group。"""

    @cli.command("market-status")
    @click.option(
        "--index",
        default="000300",
        help="指数代码（默认 000300=沪深300）",
    )
    def market_status(index: str) -> None:
        """查看当前大盘状态（牛市/熊市/震荡）。"""
        import baostock as bs  # type: ignore[import-untyped]

        from qs.market.market_regime import detect_regime

        click.echo(f"正在分析指数 {index} ...")

        bs.login()

        try:
            rs = bs.query_history_k_data_plus(
                index,
                "date,close,high,low",
                start_date="2024-01-01",
                end_date="2099-12-31",
                frequency="d",
            )

            rows = []
            while rs.error_code == "0" and rs.next():
                rows.append(rs.get_row_data())
        finally:
            bs.logout()

        if not rows:
            raise click.ClickException("无法获取指数数据，请检查代码")

        import pandas as pd

        df = pd.DataFrame(rows, columns=["date", "close", "high", "low"])
        for col in ("close", "high", "low"):
            df[col] = pd.to_numeric(df[col], errors="coerce")
        df = df.dropna(subset=["close"])

        if len(df) < 120:
            raise click.ClickException(f"数据不足（仅 {len(df)} 天），需要至少 120 天")

        result = detect_regime(df["close"])

        regime_cn = {"bullish": "牛市", "bearish": "熊市", "ranging": "震荡"}
        regime_name = regime_cn.get(result.regime.value, result.regime.value)

        # 状态图标
        icons = {"bullish": "↑", "bearish": "↓", "ranging": "→"}
        icon = icons.get(result.regime.value, "?")

        click.echo("")
        click.echo(f"  大盘状态: {icon} {regime_name}")
        click.echo(f"  MA60 斜率: {result.ma60_slope:+.2%}")
        click.echo(f"  MA120 斜率: {result.ma120_slope:+.2%}")
        click.echo(f"  价格 vs MA60: {result.price_vs_ma60:+.2%}")
        click.echo(f"  价格 vs MA120: {result.price_vs_ma120:+.2%}")
        click.echo(f"  数据范围: {df['date'].iloc[0]} ~ {df['date'].iloc[-1]} ({len(df)} 天)")
        click.echo("")

        # 建议
        if result.regime.value == "bullish":
            click.echo("  建议: 趋势策略可积极参与，注意仓位管理")
        elif result.regime.value == "bearish":
            click.echo("  建议: 熊市环境，降低仓位或空仓观望")
        else:
            click.echo("  建议: 震荡市，适合均值回归策略，注意控制风险")

    @cli.command("scan")
    @click.option(
        "--universe",
        type=click.Choice(["hs300", "zz500"]),
        default="hs300",
        help="股票池（默认 hs300）",
    )
    @click.option("--top", "top_n", default=10, type=int, help="选出 Top-N（默认 10）")
    @click.option(
        "--model",
        "model_type",
        type=click.Choice(["lightgbm", "xgboost"]),
        default="lightgbm",
        help="模型类型（默认 lightgbm）",
    )
    def scan(universe: str, top_n: int, model_type: str) -> None:
        """选股扫描：ML 自动选出最可能上涨的 Top-N 股票。"""
        from qs.factor.pipeline import FactorPipeline
        from qs.factor.store import FactorStore
        from qs.market.universe import HS300, ZZ500
        from qs.ml.cross_sectional_trainer import CrossSectionalTrainer
        from qs.ml.types import MLConfig, ModelType
        from qs.storage.paths import StoragePath

        click.echo(f"正在扫描 {universe}，选出 Top-{top_n} ...")

        # 加载标的
        factory = {"hs300": HS300, "zz500": ZZ500}.get(universe, HS300)
        uv = factory()
        sym_list = [str(s) for s in uv.symbols()]

        # 加载因子数据
        paths = StoragePath()
        store = FactorStore(paths.factors_dir)
        pipeline = FactorPipeline(store)
        panel = pipeline.load_panel(sym_list, "day", forward_period=20)

        if panel.n_rows == 0:
            raise click.ClickException(
                "无因子数据。请先运行：qs download-batch --universe " + universe
            )

        click.echo(f"  已加载 {panel.n_symbols} 只股票, {panel.n_dates} 天数据")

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

        # 打分
        scores = trainer.score(panel.df, top_n=top_n)

        click.echo("")
        click.echo(f"  Top-{top_n} 推荐:")
        click.echo(f"  {'排名':>4}  {'代码':>8}  {'得分':>8}")
        click.echo("  " + "-" * 28)
        for i, sc in enumerate(scores, 1):
            click.echo(f"  {i:>4}  {sc.symbol:>8}  {sc.score:>8.4f}")

        click.echo("")
        click.echo(
            f"  模型 R²: 训练={train_result.train_score:.4f}, 验证={train_result.val_score:.4f}"
        )
