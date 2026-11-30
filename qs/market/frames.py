"""复权日线读取工具。

读取 BaoStock 下载的 Parquet（含 adjust_factor 列），做前复权，
剔除停牌/无成交行，供策略、回测、每日信号共用。

依赖约束（architecture §5）：
    market 可依赖 commons + storage，不依赖其他业务模块。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

__all__ = ["load_adjusted_frame"]


def load_adjusted_frame(path: Path) -> pd.DataFrame:
    """读取 Parquet 并做前复权，返回日线 DataFrame。"""
    df = pd.read_parquet(path)
    if "adjust_factor" in df.columns and len(df) > 0:
        factor = df["adjust_factor"] / df["adjust_factor"].iloc[-1]
        for col in ("open", "high", "low", "close"):
            df[col] = df[col].astype(float) * factor
    df["date"] = pd.to_datetime(df["date"])
    df = df[df["volume"] > 0].sort_values("date").reset_index(drop=True)
    return df
