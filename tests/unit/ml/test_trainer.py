"""ML 训练器测试。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from qs.ml.dataset import Dataset, DatasetBuilder
from qs.ml.trainer import MLTrainer
from qs.ml.types import MLConfig, ModelType


def _make_dataset(n: int = 200, seed: int = 42) -> Dataset:
    """构造线性可拟合的合成数据。"""
    np.random.seed(seed)
    x1 = np.random.randn(n)
    x2 = np.random.randn(n)
    # y = 2*x1 + 3*x2 + noise
    y = 2 * x1 + 3 * x2 + np.random.randn(n) * 0.1
    df = pd.DataFrame({"factor_1": x1, "factor_2": x2, "label": y})
    cfg = MLConfig(
        feature_columns=["factor_1", "factor_2"],
        target_column="label",
        train_ratio=0.6,
        val_ratio=0.2,
        test_ratio=0.2,
        n_estimators=50,
        learning_rate=0.1,
    )
    return DatasetBuilder(cfg).split_time_series(df)


class TestMLTrainer:
    def test_train_lightgbm(self) -> None:
        dataset = _make_dataset()
        cfg = MLConfig(
            model_type=ModelType.LIGHTGBM,
            feature_columns=["factor_1", "factor_2"],
            target_column="label",
            n_estimators=50,
            learning_rate=0.1,
        )
        trainer = MLTrainer(cfg)
        result = trainer.train(dataset)
        assert result.model_type == ModelType.LIGHTGBM
        assert result.train_score > 0.5  # 合成线性数据 R² 应该很高
        assert result.n_train == dataset.n_train
        assert len(result.feature_importance) == 2

    def test_train_xgboost(self) -> None:
        dataset = _make_dataset()
        cfg = MLConfig(
            model_type=ModelType.XGBOOST,
            feature_columns=["factor_1", "factor_2"],
            target_column="label",
            n_estimators=50,
            learning_rate=0.1,
        )
        trainer = MLTrainer(cfg)
        result = trainer.train(dataset)
        assert result.model_type == ModelType.XGBOOST
        assert result.train_score > 0.5

    def test_save_and_load(self, tmp_path: Path) -> None:
        dataset = _make_dataset()
        cfg = MLConfig(
            model_type=ModelType.LIGHTGBM,
            feature_columns=["factor_1", "factor_2"],
            target_column="label",
            n_estimators=20,
        )
        trainer = MLTrainer(cfg)
        trainer.train(dataset)

        model_path = tmp_path / "model.lgb"
        trainer.save(model_path)
        assert model_path.exists()

        trainer2 = MLTrainer(cfg)
        trainer2.load(model_path)
        assert trainer2.model is not None

    def test_model_not_trained(self) -> None:
        trainer = MLTrainer()
        with pytest.raises(RuntimeError, match="未训练"):
            _ = trainer.model

    def test_save_no_model(self, tmp_path: Path) -> None:
        trainer = MLTrainer()
        with pytest.raises(RuntimeError):
            trainer.save(tmp_path / "model.lgb")

    def test_feature_importance(self) -> None:
        dataset = _make_dataset()
        cfg = MLConfig(
            model_type=ModelType.LIGHTGBM,
            feature_columns=["factor_1", "factor_2"],
            target_column="label",
            n_estimators=50,
        )
        trainer = MLTrainer(cfg)
        result = trainer.train(dataset)
        # factor_2 系数更大（3 vs 2），importance 应该更高
        assert result.feature_importance["factor_2"] > result.feature_importance["factor_1"]
