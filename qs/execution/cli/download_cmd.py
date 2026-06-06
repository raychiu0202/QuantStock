"""CLI 子命令 — 数据下载。

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

import click

from qs.commons.types import Symbol


def register_download_commands(cli: click.Group) -> None:
    """注册数据下载相关命令到 CLI group。"""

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

    @cli.command("download-batch")
    @click.option(
        "--universe",
        "universe_name",
        default="hs300",
        help="股票池: hs300 / zz500（默认 hs300）",
    )
    @click.option("--symbols", default=None, help="自定义标的列表，逗号分隔（优先于 --universe）")
    @click.option("--start", required=True, help="起始日期（YYYY-MM-DD）")
    @click.option("--end", required=True, help="结束日期（YYYY-MM-DD）")
    @click.option("--timeframe", default="day", help="时间框架：day / week（默认 day）")
    @click.option("--interval", default=0.3, type=float, help="下载间隔秒数（默认 0.3）")
    def download_batch(
        universe_name: str,
        symbols: str | None,
        start: str,
        end: str,
        timeframe: str,
        interval: float,
    ) -> None:
        """批量下载多股 K 线数据。"""
        from qs.market.batch_loader import BatchDataLoader
        from qs.market.types import Timeframe
        from qs.market.universe import HS300, ZZ500

        tf_map = {"day": "day", "week": "week"}
        if timeframe not in tf_map:
            raise click.BadParameter(f"不支持的 timeframe: {timeframe}", param_hint="--timeframe")
        tf_enum = Timeframe(timeframe)

        # 确定标的列表
        if symbols:
            sym_list = [s.strip() for s in symbols.split(",")]
            click.echo(f"自定义标的: {len(sym_list)} 只")
        else:
            universe_map = {"hs300": HS300, "zz500": ZZ500}
            factory = universe_map.get(universe_name)
            if factory is None:
                raise click.BadParameter(
                    f"未知股票池: {universe_name}，可选: {', '.join(universe_map)}",
                    param_hint="--universe",
                )
            uv = factory()
            sym_list = [str(s) for s in uv.symbols()]
            click.echo(f"股票池: {uv.name}，共 {len(sym_list)} 只")

        start_fmt = start.replace("-", "")
        end_fmt = end.replace("-", "")

        loader = BatchDataLoader(interval=interval)
        result = loader.download(sym_list, tf_enum, start_fmt, end_fmt)

        click.echo(f"\n下载完成: 成功 {result.success}/{result.total}")
        if result.failed > 0:
            click.echo(f"失败 {result.failed} 只:")
            for sym, err in result.failures:
                click.echo(f"  {sym}: {err}")
