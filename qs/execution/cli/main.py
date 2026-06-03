"""T7.2.1~T7.2.2: CLI 入口 — qs download / qs run-backtest。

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
    from qs.market.loaders.akshare_loader import AkshareDataLoader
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
    loader = AkshareDataLoader(store, validator)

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
    from qs.reporting.quantstats_reporter import QuantStatsReporter

    runner = BacktestRunner(symbol, start, end).cash(cash)

    # 选择策略
    if strategy_name == "ma_cross":
        from qs.strategy.builtin.ma_cross import MACrossStrategy

        runner = runner.strategy(MACrossStrategy(fast, slow))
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
    runner = runner.reporter(QuantStatsReporter(), out)

    result = runner.run(feed)
    click.echo(f"回测完成：{result.bars_processed} 根 bar，报告 → {out}")
