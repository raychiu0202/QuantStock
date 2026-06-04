"""因子数据存储——Parquet 读写。

FactorStore 负责因子数据的持久化：
- 保存：因子 DataFrame → Parquet 文件
- 加载：Parquet 文件 → 因子 DataFrame

依赖约束：仅依赖 qs.storage + qs.commons + pandas。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from qs.commons.types import Symbol

__all__ = ["FactorStore"]


class FactorStore:
    """因子数据 Parquet 存取。

    Args:
        base_dir: 因子数据根目录（通常由 StoragePath.factors_dir 提供）。
    """

    def __init__(self, base_dir: Path) -> None:
        self._base_dir = base_dir

    @property
    def base_dir(self) -> Path:
        return self._base_dir

    def save(
        self,
        df: pd.DataFrame,
        symbol: Symbol,
        timeframe: str,
    ) -> Path:
        """保存因子数据到 Parquet。

        Args:
            df:        因子 DataFrame（含日期列 + 因子列）。
            symbol:    标的代码。
            timeframe: K 线周期（如 ``"day"``）。

        Returns:
            保存的文件路径。
        """
        self._base_dir.mkdir(parents=True, exist_ok=True)
        path = self._path(symbol, timeframe)
        df.to_parquet(path, index=False, engine="pyarrow")
        return path

    def load(self, symbol: Symbol, timeframe: str) -> pd.DataFrame:
        """加载因子数据。

        Args:
            symbol:    标的代码。
            timeframe: K 线周期。

        Returns:
            因子 DataFrame。

        Raises:
            FileNotFoundError: 文件不存在。
        """
        path = self._path(symbol, timeframe)
        if not path.exists():
            raise FileNotFoundError(f"因子数据不存在: {path}")
        return pd.read_parquet(path)

    def exists(self, symbol: Symbol, timeframe: str) -> bool:
        """检查因子数据是否存在。"""
        return self._path(symbol, timeframe).exists()

    def _path(self, symbol: Symbol, timeframe: str) -> Path:
        """因子文件路径约定: {base_dir}/{symbol}_{timeframe}_factors.parquet"""
        return self._base_dir / f"{symbol}_{timeframe}_factors.parquet"
