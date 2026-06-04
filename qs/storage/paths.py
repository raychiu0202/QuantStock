"""T2.2.1: 数据存储路径约定工具。

统一管理数据目录结构，确保跨平台一致性（pathlib.Path，禁止字符串拼接）。

目录结构（architecture §4）::

    {base_dir}/
    ├── raw/          # akshare 原始下载（不复权）
    ├── adjusted/     # 复权后的 Parquet
    └── reports/      # 回测报告输出

依赖约束（architecture §5）：
    本模块仅依赖 qs.commons，不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from qs.commons.types import Symbol

__all__ = ["StoragePath"]


@dataclass(frozen=True)
class StoragePath:
    """数据存储路径约定（跨平台）。

    集中管理所有数据文件的路径计算逻辑，确保目录结构一致。
    不负责实际的文件读写（那是 ParquetStore 的职责）。

    Attributes:
        base_dir: 数据根目录，默认 ``./data``。
    """

    base_dir: Path = Path("./data")

    @property
    def raw_dir(self) -> Path:
        """原始数据目录（akshare 下载，不复权）。"""
        return self.base_dir / "raw"

    @property
    def adjusted_dir(self) -> Path:
        """复权数据目录。"""
        return self.base_dir / "adjusted"

    @property
    def reports_dir(self) -> Path:
        """回测报告输出目录。"""
        return self.base_dir / "reports"

    @property
    def factors_dir(self) -> Path:
        """因子数据目录。"""
        return self.base_dir / "factors"

    def factor_parquet(self, symbol: Symbol, timeframe_value: str) -> Path:
        """因子 Parquet 文件路径。

        Args:
            symbol:           标的代码。
            timeframe_value:  K 线周期值（如 ``"day"``）。

        Returns:
            ``{factors_dir}/{symbol}_{timeframe_value}_factors.parquet``
        """
        return self.factors_dir / f"{symbol}_{timeframe_value}_factors.parquet"

    def raw_parquet(self, symbol: Symbol, timeframe_value: str) -> Path:
        """原始 Parquet 文件路径。

        Args:
            symbol:           标的代码。
            timeframe_value:  K 线周期值（如 ``"day"``、``"week"``）。

        Returns:
            ``{raw_dir}/{symbol}_{timeframe_value}.parquet``
        """
        return self.raw_dir / f"{symbol}_{timeframe_value}.parquet"

    def adjusted_parquet(self, symbol: Symbol, timeframe_value: str) -> Path:
        """复权 Parquet 文件路径。

        Args:
            symbol:           标的代码。
            timeframe_value:  K 线周期值（如 ``"day"``、``"week"``）。

        Returns:
            ``{adjusted_dir}/{symbol}_{timeframe_value}.parquet``
        """
        return self.adjusted_dir / f"{symbol}_{timeframe_value}.parquet"
