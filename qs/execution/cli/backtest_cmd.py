"""CLI 子命令 — 回测（单股 / 批量 / Walk-forward / 参数优化）。

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

from pathlib import Path

import click

from qs.commons.types import Symbol


def _get_strategy_class(name: str):
    """根据名称获取策略类。"""
    from qs.strategy.registry import get_strategy_class

    try:
        return get_strategy_class(name)
    except KeyError:
        raise click.BadParameter(f"未知策略: {name}", param_hint="--strategy") from None


def register_backtest_commands(cli: click.Group) -> None:
    """注册回测相关命令到 CLI group。"""

    @cli.command("run-backtest")
    @click.option("--symbol", required=True, help="标的代码")
    @click.option("--start", required=True, help="回测起始日（YYYY-MM-DD）")
    @click.option("--end", required=True, help="回测结束日（YYYY-MM-DD）")
    @click.option(
        "--strategy", "strategy_name", default="ma_cross", help="策略名称（默认 ma_cross）"
    )
    @click.option("--fast", default=5, type=int, help="快线周期（默认 5）")
    @click.option("--slow", default=20, type=int, help="慢线周期（默认 20）")
    @click.option("--cash", default=100000.0, type=float, help="初始资金（默认 100000）")
    @click.option("--output", "output_dir", default=None, type=click.Path(), help="报告输出目录")
    def run_backtest(
        symbol: str,
        start: str,
        end: str,
        strategy_name: str,
        fast: int,
        slow: int,
        cash: float,
        output_dir: str | None,
    ) -> None:
        """运行回测并生成报告。"""
        from qs.execution.runner import BacktestRunner
        from qs.market.types import Timeframe
        from qs.reporting.chinese_reporter import ChineseReporter

        runner = BacktestRunner(symbol, start, end).cash(cash)

        # 选择策略
        if strategy_name == "ma_cross":
            from qs.strategy.builtin.ma_cross import MACrossStrategy

            runner = runner.strategy(MACrossStrategy(fast, slow))
        else:
            strategy_cls = _get_strategy_class(strategy_name)
            runner = runner.strategy(strategy_cls())

        # 加载数据
        from qs.market.feed import ParquetDataFeed
        from qs.storage.parquet_store import ParquetStore
        from qs.storage.paths import StoragePath

        sym = Symbol(symbol)
        paths = StoragePath()
        store = ParquetStore()

        data_path = paths.adjusted_parquet(sym, "day")
        if not data_path.exists():
            data_path = paths.raw_parquet(sym, "day")

        feed = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)
        # 收集 bars 用于检测是否有数据
        bars = list(feed)
        if not bars:
            click.echo("错误：没有可用的数据，请先运行 qs download")
            raise SystemExit(1)

        # 重建 feed（已消费）
        feed = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)

        # 设置报告
        out = Path(output_dir) if output_dir else paths.reports_dir / f"{symbol}_{start}_{end}"
        runner = runner.reporter(ChineseReporter(), out)

        result = runner.run(feed)
        click.echo(f"回测完成：{result.bars_processed} 根 bar，报告 → {out}")

    @cli.command("batch-backtest")
    @click.option("--start", required=True, help="回测起始日（YYYY-MM-DD）")
    @click.option("--end", required=True, help="回测结束日（YYYY-MM-DD）")
    @click.option(
        "--strategy",
        "strategy_name",
        default="trend_breakout",
        help="策略名称（默认 trend_breakout）",
    )
    @click.option("--symbols", default=None, help="标的列表，逗号分隔（如 603986,000001）")
    @click.option("--screen", "use_screener", is_flag=True, help="自动筛选候选标的")
    @click.option("--cash", default=100000.0, type=float, help="初始资金（默认 100000）")
    @click.option("--output", "output_dir", default=None, type=click.Path(), help="报告输出目录")
    def batch_backtest(
        start: str,
        end: str,
        strategy_name: str,
        symbols: str | None,
        use_screener: bool,
        cash: float,
        output_dir: str | None,
    ) -> None:
        """批量回测：多只标的同时回测并汇总排名。"""
        if not symbols and not use_screener:
            raise click.UsageError("必须指定 --symbols 或 --screen")

        from qs.execution.batch_runner import BatchRunner
        from qs.storage.paths import StoragePath

        strategy_cls = _get_strategy_class(strategy_name)
        strategy = strategy_cls()

        runner = BatchRunner(start, end, strategy).cash(cash)

        if use_screener:
            from qs.market.screener import StockScreener

            runner = runner.screen(StockScreener())
        else:
            assert symbols is not None
            runner = runner.symbols(symbols.split(","))

        out = Path(output_dir) if output_dir else StoragePath().reports_dir / f"batch_{start}_{end}"
        runner = runner.output_dir(out)

        results = runner.run()

        click.echo(f"\n=== 批量回测完成，共 {len(results)} 只标的 ===")
        click.echo("标的     评级   收益率     回撤   交易   胜率     年化     超额")
        click.echo("-" * 60)
        for r in results:
            click.echo(
                f"{r.symbol:<8} {r.grade:>4} {r.total_return:>+7.2f}% "
                f"{r.max_drawdown:>7.2f}% {r.num_trades:>3} {r.win_rate:>5.1f}% "
                f"{r.annual_return:>+7.2f}% {r.alpha:>+7.2f}%"
            )

    @cli.command("walk-forward")
    @click.option("--symbol", required=True, help="标的代码")
    @click.option("--start", required=True, help="总起始日（YYYY-MM-DD）")
    @click.option("--end", required=True, help="总结束日（YYYY-MM-DD）")
    @click.option(
        "--strategy",
        "strategy_name",
        default="trend_breakout",
        help="策略名称（默认 trend_breakout）",
    )
    @click.option("--train-months", default=24, type=int, help="训练窗口月数（默认 24）")
    @click.option("--test-months", default=6, type=int, help="测试窗口月数（默认 6）")
    def walk_forward(
        symbol: str,
        start: str,
        end: str,
        strategy_name: str,
        train_months: int,
        test_months: int,
    ) -> None:
        """Walk-forward 滚动窗口验证。"""
        from qs.execution.walk_forward import WalkForwardValidator

        strategy_cls = _get_strategy_class(strategy_name)

        click.echo(f"Walk-forward 验证: {symbol}, {start} ~ {end}")
        click.echo(f"  训练={train_months}月, 测试={test_months}月\n")

        wf = WalkForwardValidator(
            symbol=symbol,
            total_start=start,
            total_end=end,
            train_months=train_months,
            test_months=test_months,
        )
        results = wf.validate(strategy_cls())
        if not results:
            click.echo("无有效结果")
            raise SystemExit(1)

        summary = WalkForwardValidator.summarize(results)
        click.echo("\n=== 汇总 ===")
        click.echo(f"窗口数: {summary['windows']}")
        click.echo(f"平均测试收益: {summary['avg_test_return']:+.2f}%")
        click.echo(f"正收益窗口占比: {summary['positive_rate']:.1f}%")
        click.echo(f"训练-测试一致性: {summary['train_test_consistency']:.1f}%")
        click.echo(f"评级分布: {summary['grades']}")

    @cli.command("tune")
    @click.option("--strategy", required=True, help="策略名称")
    @click.option("--symbol", required=True, help="标的代码")
    @click.option("--trials", default=50, type=int, help="搜索次数（默认 50）")
    @click.option("--start", default="2023-01-01", help="起始日期")
    @click.option("--end", default="2025-12-31", help="结束日期")
    def tune_strategy(strategy: str, symbol: str, trials: int, start: str, end: str) -> None:
        """参数自动优化：用 Optuna 搜索策略最优参数。"""
        from qs.execution.param_tuner import ParamTuner

        click.echo(f"正在优化 {strategy} 参数（{trials} 次搜索）...")

        tuner = ParamTuner(strategy, symbol, start, end)
        result = tuner.tune(n_trials=trials)

        click.echo("")
        click.echo("  优化完成！")
        click.echo(f"  最优夏普比率: {result.best_sharpe:.2f}")
        click.echo(f"  最优总收益率: {result.best_return:+.2f}%")
        click.echo("")
        click.echo("  最优参数:")
        for k, v in result.best_params.items():
            click.echo(f"    {k}: {v}")
        click.echo("")
        click.echo("  复制以下命令使用最优参数:")
        click.echo(f"    qs run-backtest --strategy {strategy} --symbol {symbol}")
