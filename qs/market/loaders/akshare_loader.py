"""T2.3.2: AkshareDataLoader — 从 akshare 下载 A 股 / ETF K 线数据 + 复权因子。

下载流程：
1. 自动识别 ETF / 股票，调用对应 akshare 接口
2. 获取原始价 + 后复权价，计算 adjust_factor = hfq_close / raw_close
3. 返回标准 DataFrame（英文列名 + adjust_factor 列）

依赖约束（architecture §5）：
    market 可依赖 commons + storage，不依赖其他业务模块。
"""

from __future__ import annotations

from pathlib import Path

import akshare  # type: ignore[import-untyped]
import pandas as pd

from qs.market.types import Timeframe
from qs.storage.parquet_store import ParquetStore
from qs.storage.validator import DataValidator

__all__ = ["AkshareDataLoader"]

# akshare 中文列名 → 内部英文列名
_COLUMN_MAP: dict[str, str] = {
    "日期": "date",
    "开盘": "open",
    "收盘": "close",
    "最高": "high",
    "最低": "low",
    "成交量": "volume",
    "成交额": "amount",
}

# Timeframe → akshare period 参数
_PERIOD_MAP: dict[Timeframe, str] = {
    Timeframe.DAY: "daily",
    Timeframe.WEEK: "weekly",
}

# ETF 代码前缀（6 位纯数字且以这些开头 → ETF）
_ETF_PREFIXES = ("51", "15", "16", "18", "50", "52", "56", "58", "59")


def _is_etf(symbol: str) -> bool:
    """判断是否为 ETF 代码。"""
    return len(symbol) == 6 and symbol[:2] in _ETF_PREFIXES


def _fetch_hist(
    symbol: str,
    period: str,
    start_date: str,
    end_date: str,
    adjust: str,
) -> pd.DataFrame:
    """根据代码类型调用对应的 akshare 接口。"""
    if _is_etf(symbol):
        return pd.DataFrame(
            akshare.fund_etf_hist_em(
                symbol=symbol,
                period=period,
                start_date=start_date,
                end_date=end_date,
                adjust=adjust,
            )
        )
    return pd.DataFrame(
        akshare.stock_zh_a_hist(
            symbol=symbol,
            period=period,
            start_date=start_date,
            end_date=end_date,
            adjust=adjust,
        )
    )


class AkshareDataLoader:
    """从 akshare 下载 A 股 / ETF K 线数据 + 复权因子。

    使用方式::

        loader = AkshareDataLoader(store=store, validator=validator)
        df = loader.download("510300", Timeframe.DAY, "20240101", "20241231")
        loader.download_and_store("510300", Timeframe.DAY, "20240101", "20241231", path)
    """

    def __init__(self, store: ParquetStore, validator: DataValidator) -> None:
        self._store = store
        self._validator = validator

    def download(
        self,
        symbol: str,
        timeframe: Timeframe,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """下载原始数据 + 复权因子，返回标准 DataFrame。

        Args:
            symbol: 证券代码，如 "510300"（ETF）或 "000001"（股票）。
            timeframe: 日线或周线。
            start_date: 开始日期，格式 "YYYYMMDD"。
            end_date: 结束日期，格式 "YYYYMMDD"。

        Returns:
            DataFrame 含 date/open/high/low/close/volume/adjust_factor 列。

        Raises:
            RuntimeError: 网络请求失败。
        """
        period = _PERIOD_MAP[timeframe]

        try:
            raw_df = _fetch_hist(symbol, period, start_date, end_date, adjust="")
            hfq_df = _fetch_hist(symbol, period, start_date, end_date, adjust="hfq")
        except (ConnectionError, TimeoutError, OSError) as e:
            raise RuntimeError(f"网络请求失败：{e}") from e

        # 映射列名
        raw_renamed: pd.DataFrame = raw_df.rename(columns=_COLUMN_MAP)
        hfq_renamed: pd.DataFrame = hfq_df.rename(columns=_COLUMN_MAP)

        # 计算复权因子
        raw_renamed["adjust_factor"] = hfq_renamed["close"] / raw_renamed["close"]

        return raw_renamed

    def download_and_store(
        self,
        symbol: str,
        timeframe: Timeframe,
        start_date: str,
        end_date: str,
        path: Path,
    ) -> pd.DataFrame:
        """下载 + 校验 + 存储。

        Args:
            symbol: 股票代码。
            timeframe: 日线或周线。
            start_date: 开始日期。
            end_date: 结束日期。
            path: 存储 Parquet 文件路径。

        Returns:
            下载的 DataFrame。

        Raises:
            RuntimeError: 网络请求失败。
            ValueError: 数据校验失败。
        """
        df = self.download(symbol, timeframe, start_date, end_date)

        result = self._validator.validate(df)
        if not result.is_valid:
            messages = [f"[{i.rule}] {i.message}" for i in result.issues]
            raise ValueError(f"数据校验失败：{'; '.join(messages)}")

        self._store.save(df, path)
        return df
