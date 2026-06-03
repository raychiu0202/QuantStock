"""T2.3.1: DataFeed 抽象基类 + ParquetDataFeed。

DataFeed 是数据馈送器——像"放幻灯片"一样，按时间顺序一根一根把 K 线递给引擎。
ParquetDataFeed 从本地 Parquet 文件读取，支持前复权（D4）和停牌过滤（D3）。

依赖约束（architecture §5）：
    market 可依赖 commons + storage，不依赖其他业务模块。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe
from qs.storage.parquet_store import ParquetStore

__all__ = ["DataFeed", "ParquetDataFeed"]

_SHANGHAI = ZoneInfo("Asia/Shanghai")


class DataFeed(ABC):
    """数据馈送器抽象基类。

    实现迭代器协议，按时间顺序 yield MarketData。
    回测时从文件读，未来实盘时从交易所读——接口一样。
    """

    symbol: Symbol
    timeframe: Timeframe

    @abstractmethod
    def __iter__(self) -> Iterator[MarketData]:
        """按时间顺序 yield K 线。"""


class ParquetDataFeed(DataFeed):
    """从 Parquet 文件读取 K 线并 yield MarketData。

    支持前复权（D4）和停牌过滤（D3）。

    使用方式::

        store = ParquetStore()
        feed = ParquetDataFeed(
            symbol=Symbol("510300"),
            timeframe=Timeframe.DAY,
            store=store,
            path=Path("data/raw/510300_day.parquet"),
        )
        for bar in feed:
            ...
    """

    def __init__(
        self,
        symbol: Symbol,
        timeframe: Timeframe,
        store: ParquetStore,
        path: Path,
        *,
        apply_adjust: bool = True,
        skip_suspended: bool = True,
    ) -> None:
        self.symbol = symbol
        self.timeframe = timeframe
        self._store = store
        self._path = path
        self._apply_adjust = apply_adjust
        self._skip_suspended = skip_suspended

    def __iter__(self) -> Iterator[MarketData]:
        """读取 Parquet，应用复权，过滤停牌，yield MarketData。"""
        df = self._store.load(self._path)

        if len(df) == 0:
            return

        df = df.sort_values("date").reset_index(drop=True)

        # 前复权因子（D4）
        latest_factor = 1.0
        if self._apply_adjust and "adjust_factor" in df.columns:
            factors: pd.Series = df["adjust_factor"]
            latest_factor = float(factors.iloc[-1])

        for idx in range(len(df)):
            row = df.iloc[idx]

            volume = float(row["volume"])

            # 停牌过滤（D3）
            if self._skip_suspended and volume == 0:
                continue

            # 价格：是否应用前复权
            if self._apply_adjust and latest_factor != 1.0 and "adjust_factor" in df.columns:
                factor = float(row["adjust_factor"])
                ratio = factor / latest_factor
                open_price = float(row["open"]) * ratio
                high_price = float(row["high"]) * ratio
                low_price = float(row["low"]) * ratio
                close_price = float(row["close"]) * ratio
            else:
                open_price = float(row["open"])
                high_price = float(row["high"])
                low_price = float(row["low"])
                close_price = float(row["close"])

            # 时间戳：确保 tz-aware
            ts = pd.Timestamp(row["date"])
            if ts.tzinfo is None:
                timestamp = ts.replace(tzinfo=_SHANGHAI).to_pydatetime()
            else:
                timestamp = ts.to_pydatetime()

            yield MarketData(
                symbol=self.symbol,
                timestamp=timestamp,
                timeframe=self.timeframe,
                open=open_price,
                high=high_price,
                low=low_price,
                close=close_price,
                volume=volume,
                amount=float(row["amount"]) if "amount" in df.columns else None,
            )
