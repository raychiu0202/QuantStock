"""ML 类型定义测试。"""

from __future__ import annotations

import pandas as pd
import pytest

from qs.ml.types import MLConfig, ModelType, PredictionResult, TrainingResult


class TestModelType:
    def test_values(self) -> None:
        assert ModelType.LIGHTGBM.value == "lightgbm"
        assert ModelType.XGBOOST.value == "xgboost"


class TestMLConfig:
    def test_defaults(self) -> None:
        cfg = MLConfig()
        assert cfg.model_type == ModelType.LIGHTGBM
        assert cfg.forward_period == 20
        assert cfg.train_ratio + cfg.val_ratio + cfg.test_ratio == pytest.approx(1.0)

    def test_custom(self) -> None:
        cfg = MLConfig(
            model_type=ModelType.XGBOOST,
            n_estimators=100,
            learning_rate=0.1,
        )
        assert cfg.model_type == ModelType.XGBOOST
        assert cfg.n_estimators == 100


class TestTrainingResult:
    def test_fields(self) -> None:
        r = TrainingResult(
            model_type=ModelType.LIGHTGBM,
            train_score=0.8,
            val_score=0.7,
            test_score=0.6,
            n_train=100,
            n_val=20,
            n_test=20,
            feature_importance={"f1": 0.5, "f2": 0.3},
        )
        assert r.train_score == pytest.approx(0.8)
        assert r.feature_importance["f1"] == pytest.approx(0.5)


class TestPredictionResult:
    def test_fields(self) -> None:
        r = PredictionResult(
            scores=pd.Series([0.1, 0.2, 0.3]),
            model_type=ModelType.LIGHTGBM,
        )
        assert len(r.scores) == 3
