"""复权日线读取工具。

读取 Parquet（含 adjust_factor 列），做前复权，剔除停牌/无成交行，
并修正 ETF 份额拆分/合并造成的价格断层，供策略、回测、每日信号共用。

依赖约束（architecture §5）：
    market 可依赖 commons + storage，不依赖其他业务模块。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

__all__ = ["load_adjusted_frame"]

# 单日开盘 / 前收 超过该区间视为份额拆分（<0.7）或合并（>1.6）。
# A 股最宽涨跌幅为 30%（北交所），正常行情不会触发。
_SPLIT_LOW = 0.7
_SPLIT_HIGH = 1.6
_PRICE_COLS = ("open", "high", "low", "close")


def load_adjusted_frame(path: Path) -> pd.DataFrame:
    """读取 Parquet 并做前复权，返回日线 DataFrame。"""
    df = pd.read_parquet(path)
    df["date"] = pd.to_datetime(df["date"])
    df = df[df["volume"] > 0].sort_values("date").reset_index(drop=True)
    if "adjust_factor" in df.columns and len(df) > 0:
        factor = df["adjust_factor"] / df["adjust_factor"].iloc[-1]
        for col in _PRICE_COLS:
            df[col] = df[col].astype(float) * factor
    return _repair_share_splits(df)


def _repair_share_splits(df: pd.DataFrame) -> pd.DataFrame:
    """修正复权因子未覆盖的份额拆分/合并断层。

    对每个断层日，把之前所有价格乘以 open/前收 的比值、成交量乘以倒数，
    使价格与量能连续。已由 adjust_factor 处理过的除权不会触发。
    """
    if len(df) < 2 or not {"open", "close", "volume"} <= set(df.columns):
        return df

    opens = df["open"].to_numpy(dtype=float)
    closes = df["close"].to_numpy(dtype=float)
    price_cols = [c for c in _PRICE_COLS if c in df.columns]
    for col in (*price_cols, "volume"):
        df[col] = df[col].astype(float)
    columns = list(df.columns)
    vol_pos = columns.index("volume")

    for i in range(1, len(df)):
        prev = closes[i - 1]
        if prev <= 0:
            continue
        ratio = opens[i] / prev
        if _SPLIT_LOW <= ratio <= _SPLIT_HIGH:
            continue
        for col in price_cols:
            df.iloc[:i, columns.index(col)] = df[col].to_numpy(dtype=float)[:i] * ratio
        df.iloc[:i, vol_pos] = df["volume"].to_numpy(dtype=float)[:i] / ratio
    return df
