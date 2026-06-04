"""数据集构建器——特征工程 + 标签生成 + 时序切分。

核心设计：
- 强制按时间顺序 train/val/test 切分，防止未来信息泄露
- 标签 = 未来 N 日收益率（可配置分位数二值化）

依赖约束：仅依赖 qs.ml.types + qs.factor + pandas/numpy。
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from qs.ml.types import MLConfig

__all__ = ["DatasetBuilder", "Dataset"]


@dataclass(frozen=True)
class Dataset:
    """切分后的数据集。

    Attributes:
        train:  训练集 DataFrame。
        val:    验证集 DataFrame。
        test:   测试集 DataFrame。
        config: 使用的 MLConfig。
    """

    train: pd.DataFrame
    val: pd.DataFrame
    test: pd.DataFrame
    config: MLConfig

    @property
    def n_train(self) -> int:
        return len(self.train)

    @property
    def n_val(self) -> int:
        return len(self.val)

    @property
    def n_test(self) -> int:
        return len(self.test)


class DatasetBuilder:
    """数据集构建器。

    Args:
        config: ML 训练配置。
    """

    def __init__(self, config: MLConfig | None = None) -> None:
        self._config = config or MLConfig()

    @property
    def config(self) -> MLConfig:
        return self._config

    def generate_labels(
        self,
        df: pd.DataFrame,
        price_col: str = "close",
        binary: bool = False,
        quantile_threshold: float = 0.5,
    ) -> pd.DataFrame:
        """生成标签列。

        Args:
            df:                 包含收盘价的 DataFrame。
            price_col:          收盘价列名。
            binary:             是否二值化标签。
            quantile_threshold: 二值化时的分位数阈值。

        Returns:
            添加了 ``label`` 列的 DataFrame。
        """
        result = df.copy()
        forward_ret = (
            result[price_col]
            .pct_change(self._config.forward_period)
            .shift(-self._config.forward_period)
        )
        if binary:
            threshold = forward_ret.quantile(quantile_threshold)
            result[self._config.target_column] = (forward_ret > threshold).astype(float)
        else:
            result[self._config.target_column] = forward_ret
        return result

    def split_time_series(self, df: pd.DataFrame) -> Dataset:
        """时序切分（严格按时间顺序）。

        Args:
            df: 包含特征 + 标签的 DataFrame。

        Returns:
            Dataset 包含 train/val/test 三个子集。

        Raises:
            ValueError: 数据不足以切分。
        """
        n = len(df)
        cfg = self._config
        n_train = int(n * cfg.train_ratio)
        n_val = int(n * cfg.val_ratio)

        if n_train < 1 or n_val < 1 or (n - n_train - n_val) < 1:
            raise ValueError(f"数据不足：共 {n} 行，需要至少 3 行完成 train/val/test 切分")

        train = df.iloc[:n_train].reset_index(drop=True)
        val = df.iloc[n_train : n_train + n_val].reset_index(drop=True)
        test = df.iloc[n_train + n_val :].reset_index(drop=True)

        return Dataset(train=train, val=val, test=test, config=cfg)

    def prepare(
        self,
        df: pd.DataFrame,
        price_col: str = "close",
        binary: bool = False,
    ) -> Dataset:
        """一站式：生成标签 + 切分。

        Args:
            df:      原始 DataFrame（含因子列 + 收盘价）。
            price_col: 收盘价列名。
            binary:  是否二值化。

        Returns:
            Dataset。
        """
        labeled = self.generate_labels(df, price_col=price_col, binary=binary)
        # 去掉 NaN（前瞻窗口产生的 NaN）
        feature_cols = self._config.feature_columns
        all_cols = feature_cols + [self._config.target_column]
        existing_cols = [c for c in all_cols if c in labeled.columns]
        labeled = labeled.dropna(subset=existing_cols)
        return self.split_time_series(labeled)
