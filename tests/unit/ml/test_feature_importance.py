"""特征重要性测试。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from qs.ml.dataset import DatasetBuilder
from qs.ml.feature_importance import FeatureImportance
from qs.ml.trainer import MLTrainer
from qs.ml.types import MLConfig, ModelType, TrainingResult


def _train_result() -> TrainingResult:
    """获取一个训练好的 TrainingResult。"""
    np.random.seed(42)
    n = 200
    df = pd.DataFrame(
        {
            "f1": np.random.randn(n),
            "f2": np.random.randn(n),
            "label": np.random.randn(n),
        }
    )
    cfg = MLConfig(
        model_type=ModelType.LIGHTGBM,
        feature_columns=["f1", "f2"],
        target_column="label",
        n_estimators=20,
    )
    dataset = DatasetBuilder(cfg).split_time_series(df)
    return MLTrainer(cfg).train(dataset)


class TestFeatureImportance:
    def test_to_dataframe(self) -> None:
        result = _train_result()
        df = FeatureImportance.to_dataframe(result)
        assert "feature" in df.columns
        assert "importance" in df.columns
        assert len(df) == 2

    def test_top_features(self) -> None:
        result = _train_result()
        top = FeatureImportance.top_features(result, n=1)
        assert len(top) == 1

    def test_empty_importance(self) -> None:
        result = TrainingResult(
            model_type=ModelType.LIGHTGBM,
            train_score=0,
            val_score=0,
            test_score=0,
            n_train=0,
            n_val=0,
            n_test=0,
        )
        df = FeatureImportance.to_dataframe(result)
        assert df.empty
        assert FeatureImportance.top_features(result) == []

    def test_plot(self, tmp_path: Path) -> None:
        result = _train_result()
        output = FeatureImportance.plot(result, tmp_path / "importance.png")
        assert output.exists()
        assert output.stat().st_size > 0
