"""数据集构建器测试。"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from qs.ml.dataset import Dataset, DatasetBuilder
from qs.ml.types import MLConfig


@pytest.fixture()
def sample_df() -> pd.DataFrame:
    """100 行带因子列的 DataFrame。"""
    np.random.seed(42)
    n = 100
    return pd.DataFrame(
        {
            "close": 10.0 + np.cumsum(np.random.randn(n) * 0.1),
            "factor_a": np.random.randn(n),
            "factor_b": np.random.randn(n),
        }
    )


class TestDatasetBuilder:
    def test_generate_labels(self, sample_df: pd.DataFrame) -> None:
        cfg = MLConfig(forward_period=5)
        builder = DatasetBuilder(cfg)
        result = builder.generate_labels(sample_df)
        assert "label" in result.columns
        # 最后 5 行标签应该是 NaN（前瞻窗口超出数据）
        assert result["label"].iloc[-5:].isna().all()

    def test_generate_labels_binary(self, sample_df: pd.DataFrame) -> None:
        builder = DatasetBuilder(MLConfig(forward_period=5))
        result = builder.generate_labels(sample_df, binary=True)
        unique = result["label"].dropna().unique()
        assert set(unique).issubset({0.0, 1.0})

    def test_split_time_series(self, sample_df: pd.DataFrame) -> None:
        cfg = MLConfig(train_ratio=0.6, val_ratio=0.2, test_ratio=0.2)
        builder = DatasetBuilder(cfg)
        dataset = builder.split_time_series(sample_df)
        assert isinstance(dataset, Dataset)
        assert dataset.n_train == 60
        assert dataset.n_val == 20
        assert dataset.n_test == 20

    def test_split_insufficient_data(self) -> None:
        df = pd.DataFrame({"a": [1, 2]})
        builder = DatasetBuilder(MLConfig())
        with pytest.raises(ValueError, match="数据不足"):
            builder.split_time_series(df)

    def test_prepare_full_pipeline(self, sample_df: pd.DataFrame) -> None:
        cfg = MLConfig(
            forward_period=5,
            feature_columns=["factor_a", "factor_b"],
            train_ratio=0.6,
            val_ratio=0.2,
        )
        builder = DatasetBuilder(cfg)
        dataset = builder.prepare(sample_df, binary=False)
        assert dataset.n_train > 0
        assert dataset.n_val > 0
        assert dataset.n_test > 0
        assert "label" in dataset.train.columns
