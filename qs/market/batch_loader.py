"""批量数据下载器 — 多股数据批量下载 + 存储管理。

包装 AkshareDataLoader，支持按 Universe 或自定义列表批量下载，
含进度条、限速、失败重试、结果汇总。

依赖约束：
    market 可依赖 commons + storage，不依赖其他业务模块。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import click

from qs.commons.types import Symbol
from qs.market.loaders.akshare_loader import AkshareDataLoader
from qs.market.types import Timeframe
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath
from qs.storage.validator import DataValidator

__all__ = ["BatchDataLoader", "BatchResult"]


@dataclass
class BatchResult:
    """批量下载结果。"""

    total: int = 0
    success: int = 0
    failed: int = 0
    skipped: int = 0
    failures: list[tuple[str, str]] = field(default_factory=list)

    @property
    def success_rate(self) -> float:
        if self.total == 0:
            return 0.0
        return self.success / self.total


class BatchDataLoader:
    """批量数据下载器。

    Args:
        interval: 每次下载间隔秒数（避免限速），默认 0.3。
        retries: 失败重试次数，默认 1。
    """

    def __init__(self, interval: float = 0.3, retries: int = 1) -> None:
        if interval < 0:
            raise ValueError(f"interval 必须 >= 0，收到 {interval}")
        if retries < 0:
            raise ValueError(f"retries 必须 >= 0，收到 {retries}")
        self._interval = interval
        self._retries = retries

    def download(
        self,
        symbols: list[str] | list[Symbol],
        timeframe: Timeframe,
        start_date: str,
        end_date: str,
        show_progress: bool = True,
    ) -> BatchResult:
        """批量下载多股数据。

        Args:
            symbols: 标的代码列表。
            timeframe: 日线或周线。
            start_date: 开始日期，格式 "YYYYMMDD"。
            end_date: 结束日期，格式 "YYYYMMDD"。
            show_progress: 是否显示进度条。

        Returns:
            BatchResult 汇总。
        """
        sym_list = [str(s) for s in symbols]
        result = BatchResult(total=len(sym_list))

        if show_progress:
            with click.progressbar(
                sym_list, label="批量下载", show_pos=True, show_percent=True
            ) as bar:
                for sym in bar:
                    self._download_one(sym, timeframe, start_date, end_date, result)
        else:
            for sym in sym_list:
                self._download_one(sym, timeframe, start_date, end_date, result)

        return result

    def _download_one(
        self,
        sym: str,
        timeframe: Timeframe,
        start_date: str,
        end_date: str,
        result: BatchResult,
    ) -> None:
        """下载单只股票。"""
        paths = StoragePath()
        store = ParquetStore()
        validator = DataValidator()
        loader = AkshareDataLoader(store, validator)

        sym_obj = Symbol(sym)
        raw_path = paths.raw_parquet(sym_obj, timeframe.value)
        ok = False

        for attempt in range(self._retries + 1):
            try:
                loader.download_and_store(sym, timeframe, start_date, end_date, raw_path)
                result.success += 1
                ok = True
                break
            except Exception as e:
                if attempt < self._retries:
                    time.sleep(self._interval)
                else:
                    result.failures.append((sym, str(e)))

        if not ok:
            result.failed += 1

        if self._interval > 0:
            time.sleep(self._interval)
