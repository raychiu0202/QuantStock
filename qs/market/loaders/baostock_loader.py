"""BaoStockDataLoader — 使用 baostock 下载 A 股 K 线数据 + 复权因子。

下载流程：
1. baostock 登录 → 查询原始价 + 后复权价 → 登出
2. 计算 adjust_factor = hfq_close / raw_close
3. 返回标准 DataFrame（英文列名 + adjust_factor 列）

数据源：证券宝（www.baostock.com），无需注册/Token。

依赖约束（architecture §5）：
    market 可依赖 commons + storage，不依赖其他业务模块。
"""

from __future__ import annotations

from pathlib import Path

import baostock as bs  # type: ignore[import-untyped]
import pandas as pd

from qs.market.types import Timeframe
from qs.storage.parquet_store import ParquetStore
from qs.storage.validator import DataValidator

__all__ = ["BaoStockDataLoader"]

# baostock 返回列 → 内部英文列名
_COLUMN_MAP: dict[str, str] = {
    "date": "date",
    "open": "open",
    "high": "high",
    "low": "low",
    "close": "close",
    "volume": "volume",
    "amount": "amount",
}

# Timeframe → baostock frequency
_FREQ_MAP: dict[Timeframe, str] = {
    Timeframe.DAY: "d",
    Timeframe.WEEK: "w",
}


# 6 位代码 → baostock 代码（sz.000001 / sh.600000）
def _to_baostock_code(symbol: str) -> str:
    """将 6 位股票/ETF 代码转为 baostock 格式。

    沪市：6 开头股票、9 开头 B 股、5 开头 ETF（51/52/56/58/59）。
    深市：0/3 开头股票、15/16/18 开头 ETF。
    """
    if symbol.startswith(("6", "9", "5")):
        return f"sh.{symbol}"
    return f"sz.{symbol}"


def _query_k_data(
    symbol: str,
    frequency: str,
    start_date: str,
    end_date: str,
    adjustflag: str,
) -> pd.DataFrame:
    """查询单次 K 线数据，返回 DataFrame。"""
    bs_code = _to_baostock_code(symbol)
    fields = "date,open,high,low,close,volume,amount"

    rs = bs.query_history_k_data_plus(
        bs_code,
        fields,
        start_date=start_date,
        end_date=end_date,
        frequency=frequency,
        adjustflag=adjustflag,
    )

    rows: list[list[str]] = []
    while rs.next():
        rows.append(rs.get_row_data())

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows, columns=fields.split(","))
    # baostock 返回字符串，转为数值
    for col in ("open", "high", "low", "close", "volume", "amount"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


class BaoStockDataLoader:
    """使用 baostock 下载 A 股 K 线数据 + 复权因子。

    使用方式::

        loader = BaoStockDataLoader(store=store, validator=validator)
        df = loader.download("000001", Timeframe.DAY, "20240101", "20241231")
        loader.download_and_store("000001", Timeframe.DAY, "20240101", "20241231", path)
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
            symbol: 证券代码，如 "000001"。
            timeframe: 日线或周线。
            start_date: 开始日期，格式 "YYYYMMDD"。
            end_date: 结束日期，格式 "YYYYMMDD"。

        Returns:
            DataFrame 含 date/open/high/low/close/volume/amount/adjust_factor 列。

        Raises:
            RuntimeError: 网络请求失败。
        """
        frequency = _FREQ_MAP[timeframe]
        # baostock 要求 YYYY-MM-DD 格式
        start_fmt = f"{start_date[:4]}-{start_date[4:6]}-{start_date[6:8]}"
        end_fmt = f"{end_date[:4]}-{end_date[4:6]}-{end_date[6:8]}"

        try:
            bs.login()

            raw_df = _query_k_data(symbol, frequency, start_fmt, end_fmt, adjustflag="3")
            hfq_df = _query_k_data(symbol, frequency, start_fmt, end_fmt, adjustflag="1")
        except Exception as e:
            raise RuntimeError(f"baostock 请求失败：{e}") from e
        finally:
            bs.logout()

        if raw_df.empty:
            return raw_df

        # 计算复权因子 = 后复权价 / 原始价（按日期对齐，避免停牌行错位）
        hfq_close = hfq_df.set_index("date")["close"]
        raw_df = raw_df.copy()
        raw_df["adjust_factor"] = raw_df["date"].map(hfq_close) / raw_df["close"]

        # 剔除停牌/无成交/复权因子缺失的行（DEC-019：停牌跳过该 Bar）
        raw_df = raw_df.dropna(subset=["open", "high", "low", "close", "volume", "adjust_factor"])
        raw_df = raw_df[raw_df["volume"] > 0].reset_index(drop=True)

        return raw_df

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

        if df.empty:
            raise ValueError(f"未获取到数据：{symbol} {start_date}~{end_date}")

        result = self._validator.validate(df)
        if not result.is_valid:
            messages = [f"[{i.rule}] {i.message}" for i in result.issues]
            raise ValueError(f"数据校验失败：{'; '.join(messages)}")

        self._store.save(df, path)
        return df
