"""CLI 子命令 — 组合回测 + 轮动回测。

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

from pathlib import Path

import click

from qs.commons.types import Symbol


def _get_strategy_factory(name: str):
    """获取策略工厂函数。"""
    if name == "ma_cross":
        from qs.strategy.builtin.ma_cross import MACrossStrategy

        return MACrossStrategy
    elif name == "trend_breakout":
        from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

        return TrendBreakoutStrategy
    elif name == "bollinger_revert":
        from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy

        return BollingerRevertStrategy
    else:
        raise click.BadParameter(f"未知策略: {name}", param_hint="--strategy")


def register_portfolio_commands(cli: click.Group) -> None:
    """注册组合/轮动回测相关命令到 CLI group。"""

    @cli.command("portfolio-backtest")
    @click.option(
        "--symbols",
        required=True,
        help="标的列表，逗号分隔（如 600519,000858,601318）",
    )
    @click.option("--start", required=True, help="回测起始日（YYYY-MM-DD）")
    @click.option("--end", required=True, help="回测结束日（YYYY-MM-DD）")
    @click.option(
        "--strategy",
        "strategy_name",
        default="ma_cross",
        help="策略名称（默认 ma_cross）",
    )
    @click.option("--cash", default=500000.0, type=float, help="初始资金（默认 500000）")
    @click.option("--output", "output_dir", default=None, type=click.Path(), help="报告输出目录")
    def portfolio_backtest(
        symbols: str,
        start: str,
        end: str,
        strategy_name: str,
        cash: float,
        output_dir: str | None,
    ) -> None:
        """多品种组合回测：共享资金池 + 组合风控 + 组合分析报告。"""
        from datetime import date as _date

        from qs.backtest.engine import BacktestEngine
        from qs.backtest.types import BacktestConfig
        from qs.broker.broker import SimulatedBroker
        from qs.broker.fees import FeeModel
        from qs.broker.slippage import FixedSlippage
        from qs.market.feed import DataFeed, ParquetDataFeed
        from qs.market.multi_feed import MultiDataFeed
        from qs.market.sector import SectorClassifier
        from qs.market.types import Timeframe
        from qs.portfolio.portfolio import Portfolio
        from qs.reporting.portfolio_reporter import PortfolioReporter
        from qs.risk.basic import RiskRules
        from qs.risk.portfolio_risk import PortfolioRiskManager, PortfolioRiskRules
        from qs.storage.parquet_store import ParquetStore
        from qs.storage.paths import StoragePath
        from qs.strategy.portfolio_strategy import PortfolioStrategy

        sym_list = [Symbol(s.strip()) for s in symbols.split(",")]
        if len(sym_list) < 2:
            raise click.BadParameter("至少需要 2 个品种", param_hint="--symbols")

        # 策略工厂
        strategy_factory = _get_strategy_factory(strategy_name)

        # 加载数据
        paths = StoragePath()
        store = ParquetStore()
        feeds: dict[Symbol, DataFeed] = {}
        prices_dict = {}
        for sym in sym_list:
            data_path = paths.raw_parquet(sym, "day")
            if not data_path.exists():
                click.echo(f"  跳过 {sym}: 无数据，请先 qs download")
                continue
            feeds[sym] = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)

        if not feeds:
            click.echo("错误：无可用数据")
            raise SystemExit(1)

        click.echo(f"加载 {len(feeds)} 个品种: {', '.join(str(s) for s in feeds)}")

        # 提取价格序列（用于相关性分析）
        for sym in feeds:
            p = paths.raw_parquet(sym, "day")
            feed_tmp = ParquetDataFeed(sym, Timeframe.DAY, store, p)
            prices_dict[sym] = [bar.close for bar in feed_tmp]

        # 构建
        classifier = SectorClassifier()
        config = BacktestConfig(
            symbol=list(feeds.keys())[0],
            symbols=tuple(feeds.keys()),
            start_date=_date.fromisoformat(start),
            end_date=_date.fromisoformat(end),
            initial_cash=cash,
        )
        pf = Portfolio.create(initial_cash=cash)
        strat = PortfolioStrategy({sym: strategy_factory for sym in feeds})
        rm = PortfolioRiskManager(
            PortfolioRiskRules(
                base_rules=RiskRules(max_drawdown=0.30),
                max_total_exposure=0.80,
                max_symbol_weight=0.30,
                max_sector_weight=0.40,
            ),
            sector_classifier=classifier,
        )
        engine = BacktestEngine(
            config=config,
            data_feed=MultiDataFeed(feeds),
            strategy=strat,
            risk_manager=rm,
            broker=SimulatedBroker(FixedSlippage(), FeeModel()),
            portfolio=pf,
        )

        result = engine.run()

        # 生成报告
        out = Path(output_dir) if output_dir else paths.reports_dir / f"portfolio_{start}_{end}"
        reporter = PortfolioReporter(classifier=classifier, prices=prices_dict)
        report_path = reporter.generate(result, out)

        # 输出摘要
        from qs.execution.portfolio_evaluator import PortfolioEvaluator

        ev = PortfolioEvaluator()
        metrics = ev.evaluate(pf, prices=prices_dict)

        click.echo("\n=== 组合回测完成 ===")
        click.echo(f"品种: {len(feeds)} 个 | Bars: {result.bars_processed}")
        click.echo(f"总收益: {metrics.total_return:+.2f}% | 年化: {metrics.annual_return:+.2f}%")
        click.echo(f"夏普: {metrics.sharpe_ratio:.2f} | 回撤: {metrics.max_drawdown:.2%}")
        click.echo(f"交易: {len(pf.trades)} 笔")
        click.echo(f"报告 → {report_path}")

    @cli.command("run-rotation")
    @click.option(
        "--universe",
        "universe_name",
        default="hs300",
        help="股票池: hs300 / zz500（默认 hs300）",
    )
    @click.option("--symbols", default=None, help="自定义标的列表，逗号分隔（优先于 --universe）")
    @click.option("--start", required=True, help="回测起始日（YYYY-MM-DD）")
    @click.option("--end", required=True, help="回测结束日（YYYY-MM-DD）")
    @click.option("--n-stocks", default=10, type=int, help="持仓股票数（默认 10）")
    @click.option("--rebalance-days", default=20, type=int, help="再平衡间隔交易日（默认 20）")
    @click.option("--cash", default=1_000_000.0, type=float, help="初始资金（默认 1000000）")
    @click.option(
        "--model-path",
        default=None,
        type=click.Path(exists=True),
        help="预训练模型路径（.joblib）",
    )
    @click.option("--forward-period", default=20, type=int, help="前瞻收益窗口（默认 20）")
    @click.option(
        "--walk-forward", "wf_mode", is_flag=True, help="Walk-forward 滚动训练（消除前视偏差）"
    )
    @click.option("--train-window", default=120, type=int, help="训练窗口（交易日，默认 120）")
    def run_rotation(
        universe_name: str,
        symbols: str | None,
        start: str,
        end: str,
        n_stocks: int,
        rebalance_days: int,
        cash: float,
        model_path: str | None,
        forward_period: int,
        wf_mode: bool,
        train_window: int,
    ) -> None:
        """ML Top-N 股票轮动回测。"""
        import time

        from qs.backtest.cross_sectional_engine import CrossSectionalEngine
        from qs.factor.pipeline import FactorPipeline
        from qs.factor.store import FactorStore
        from qs.ml.cross_sectional_trainer import CrossSectionalTrainer
        from qs.ml.types import MLConfig, ModelType
        from qs.storage.paths import StoragePath

        t0 = time.time()

        # 确定标的列表
        sym_list: list[str]
        if symbols:
            sym_list = [s.strip() for s in symbols.split(",")]
            click.echo(f"自定义标的: {len(sym_list)} 只")
        else:
            from qs.market.universe import HS300, ZZ500

            universe_map = {"hs300": HS300, "zz500": ZZ500}
            factory = universe_map.get(universe_name)
            if factory is None:
                raise click.BadParameter(f"未知股票池: {universe_name}", param_hint="--universe")
            uv = factory()
            sym_list = [str(s) for s in uv.symbols()]
            click.echo(f"股票池: {uv.name}，共 {len(sym_list)} 只")

        # 加载因子数据
        click.echo("加载因子数据...")
        paths = StoragePath()
        store = FactorStore(paths.factors_dir)
        pipeline = FactorPipeline(store)
        panel = pipeline.load_panel(
            sym_list, "day", forward_period=forward_period, include_close=True
        )

        if panel.n_rows == 0:
            click.echo("错误：无可用因子数据，请先运行 qs factor compute")
            raise SystemExit(1)

        click.echo(f"面板数据: {panel.n_symbols} 只股票, {panel.n_dates} 天, {panel.n_rows} 行")

        # 训练或加载模型
        cfg = MLConfig(
            model_type=ModelType.LIGHTGBM,
            feature_columns=panel.factor_names,
            target_column="forward_return",
            n_estimators=100,
            learning_rate=0.05,
            train_ratio=0.6,
            val_ratio=0.2,
            test_ratio=0.2,
        )
        trainer = CrossSectionalTrainer(cfg)

        if wf_mode:
            click.echo("Walk-forward 模式: 每个再平衡日滚动训练")
        elif model_path:
            click.echo(f"加载预训练模型: {model_path}")
            trainer.load(Path(model_path))
        else:
            click.echo("训练 ML 模型...")
            train_result = trainer.train(panel.df)
            click.echo(
                f"训练完成: train_r²={train_result.train_score:.4f}, "
                f"val_r²={train_result.val_score:.4f}, "
                f"test_r²={train_result.test_score:.4f}"
            )

        # 运行轮动回测
        mode_label = "Walk-forward" if wf_mode else "预训练"
        click.echo(f"\n运行轮动回测 ({mode_label}): Top-{n_stocks}, 每 {rebalance_days} 天再平衡")
        engine = CrossSectionalEngine(
            panel_df=panel.df,
            trainer=trainer if not wf_mode else trainer,
            n_stocks=n_stocks,
            rebalance_days=rebalance_days,
            initial_cash=cash,
            walk_forward=wf_mode,
            train_window=train_window,
        )

        from datetime import date as _date

        result = engine.run(
            start_date=_date.fromisoformat(start),
            end_date=_date.fromisoformat(end),
        )

        elapsed = time.time() - t0

        # 输出结果
        click.echo(f"\n{'=' * 50}")
        click.echo(f"ML Top-{n_stocks} 轮动回测结果")
        click.echo(f"{'=' * 50}")
        click.echo(f"回测区间: {start} ~ {end}")
        click.echo(f"初始资金: {cash:,.0f}")
        click.echo(f"最终权益: {result.final_equity:,.0f}")
        click.echo(f"总收益率: {result.total_return:+.2%}")
        click.echo(f"年化收益: {result.annual_return:+.2%}")
        click.echo(f"最大回撤: {result.max_drawdown:.2%}")
        click.echo(f"夏普比率: {result.sharpe_ratio:.2f}")
        click.echo(f"再平衡:   {result.n_rebalances} 次")
        click.echo(f"交易笔数: {result.n_trades} 笔")
        click.echo(f"评级:     {result.grade}")
        click.echo(f"耗时:     {elapsed:.1f}s")
