"""T2.2.2: Parquet 文件读写（封装 pyarrow）。

ParquetStore 是通用 DataFrame 持久化工具——不感知 MarketData。
MarketData ↔ DataFrame 的转换由 market 模块负责（architecture §5 依赖方向）。

依赖约束（architecture §5）：
    本模块仅依赖 qs.commons + pyarrow/pandas，不依赖其他业务模块。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

__all__ = ["ParquetStore"]


class ParquetStore:
    """Parquet 文件读写（封装 pyarrow 引擎）。

    使用方式::

        store = ParquetStore()
        store.save(df, path)
        df = store.load(path)
    """

    def save(self, df: pd.DataFrame, path: Path) -> None:
        """写入 DataFrame 到 Parquet 文件。

        自动创建父目录（跨平台安全）。

        Args:
            df:   要持久化的 DataFrame。
            path: 目标文件路径。

        Raises:
            ValueError: df 为 None。
        """
        if df is None:
            raise ValueError("不能保存 None DataFrame。")
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(path, engine="pyarrow", index=False)

    def load(self, path: Path) -> pd.DataFrame:
        """读取 Parquet 文件为 DataFrame。

        Args:
            path: Parquet 文件路径。

        Returns:
            加载的 DataFrame。

        Raises:
            FileNotFoundError: 文件不存在。
            Exception: 文件损坏或格式错误。
        """
        if not path.exists():
            raise FileNotFoundError(f"Parquet 文件不存在：{path}")
        return pd.read_parquet(path, engine="pyarrow")  # type: ignore[call-overload]

    def exists(self, path: Path) -> bool:
        """检查 Parquet 文件是否存在。

        Args:
            path: 文件路径。

        Returns:
            文件存在返回 True。
        """
        return path.exists()
