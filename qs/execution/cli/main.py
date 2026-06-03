"""T7.2.1~T7.2.2: CLI 入口 — qs download / qs run-backtest / qs batch-backtest。

使用 click 构建，入口定义在 pyproject.toml [project.scripts]。

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

from pathlib import Path

import click

from qs.commons.types import Symbol

__all__ = ["cli"]


@click.group()
@click.version_option(package_name="qs")
def cli() -> None:
    """qs — A 股量化回测系统。"""


@cli.command("download")
@click.option("--symbol", required=True, help="标的代码（如 510300）")
@click.option("--start", required=True, help="起始日期（YYYY-MM-DD）")
@click.option("--end", required=True, help="结束日期（YYYY-MM-DD）")
@click.option("--timeframe", default="day", help="时间框架：day / week（默认 day）")
def download(symbol: str, start: str, end: str, timeframe: str) -> None:
    """下载 A 股 K 线数据并存为 Parquet。"""
    from qs.market.loaders.baostock_loader import BaoStockDataLoader
    from qs.market.types import Timeframe
    from qs.storage.parquet_store import ParquetStore
    from qs.storage.paths import StoragePath
    from qs.storage.validator import DataValidator

    sym = Symbol(symbol)
    tf_map = {"day": "day", "week": "week"}
    tf_str = tf_map.get(timeframe)
    if tf_str is None:
        raise click.BadParameter(f"不支持的 timeframe: {timeframe}", param_hint="--timeframe")
    tf_enum = Timeframe(tf_str)

    click.echo(f"正在下载 {sym} ({start} ~ {end}, {tf_str})...")

    paths = StoragePath()
    raw_path = paths.raw_parquet(sym, tf_str)
    store = ParquetStore()
    validator = DataValidator()
    loader = BaoStockDataLoader(store, validator)

    start_fmt = start.replace("-", "")
    end_fmt = end.replace("-", "")
    df = loader.download_and_store(symbol, tf_enum, start_fmt, end_fmt, raw_path)
    click.echo(f"下载完成，共 {len(df)} 条记录 → {raw_path}")


@cli.command("run-backtest")
@click.option("--symbol", required=True, help="标的代码")
@click.option("--start", required=True, help="回测起始日（YYYY-MM-DD）")
@click.option("--end", required=True, help="回测结束日（YYYY-MM-DD）")
@click.option("--strategy", "strategy_name", default="ma_cross", help="策略名称（默认 ma_cross）")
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
    elif strategy_name == "trend_breakout":
        from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

        runner = runner.strategy(TrendBreakoutStrategy())
    elif strategy_name == "bollinger_revert":
        from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy

        runner = runner.strategy(BollingerRevertStrategy())
    elif strategy_name == "combined":
        from qs.strategy.builtin.combined import CombinedStrategy

        runner = runner.strategy(CombinedStrategy())
    else:
        raise click.BadParameter(f"未知策略: {strategy_name}", param_hint="--strategy")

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
    "--strategy", "strategy_name", default="trend_breakout", help="策略名称（默认 trend_breakout）"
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

    # 选择策略
    from qs.strategy.base import Strategy

    strategy: Strategy
    if strategy_name == "trend_breakout":
        from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

        strategy = TrendBreakoutStrategy()
    elif strategy_name == "ma_cross":
        from qs.strategy.builtin.ma_cross import MACrossStrategy

        strategy = MACrossStrategy()
    elif strategy_name == "bollinger_revert":
        from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy

        strategy = BollingerRevertStrategy()
    elif strategy_name == "combined":
        from qs.strategy.builtin.combined import CombinedStrategy

        strategy = CombinedStrategy()
    else:
        raise click.BadParameter(f"未知策略: {strategy_name}", param_hint="--strategy")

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
