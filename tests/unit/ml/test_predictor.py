"""ML 预测器测试。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from qs.ml.dataset import DatasetBuilder
from qs.ml.predictor import MLPredictor
from qs.ml.trainer import MLTrainer
from qs.ml.types import MLConfig, ModelType


@pytest.fixture()
def trained_model(tmp_path: Path) -> tuple[Path, list[str]]:
    """训练并保存一个模型，返回路径和特征列名。"""
    np.random.seed(42)
    n = 200
    x1 = np.random.randn(n)
    x2 = np.random.randn(n)
    y = x1 + x2 + np.random.randn(n) * 0.1
    df = pd.DataFrame({"factor_1": x1, "factor_2": x2, "label": y})

    feature_cols = ["factor_1", "factor_2"]
    cfg = MLConfig(
        model_type=ModelType.LIGHTGBM,
        feature_columns=feature_cols,
        target_column="label",
        n_estimators=20,
    )
    dataset = DatasetBuilder(cfg).split_time_series(df)
    trainer = MLTrainer(cfg)
    trainer.train(dataset)

    model_path = tmp_path / "model.lgb"
    trainer.save(model_path)
    return model_path, feature_cols


class TestMLPredictor:
    def test_predict(
        self,
        trained_model: tuple[Path, list[str]],
    ) -> None:
        model_path, feature_cols = trained_model
        predictor = MLPredictor(
            model_type=ModelType.LIGHTGBM,
            feature_cols=feature_cols,
        )
        predictor.load(model_path)

        df = pd.DataFrame({"factor_1": [1.0, 2.0], "factor_2": [3.0, 4.0]})
        result = predictor.predict(df)
        assert len(result.scores) == 2
        assert result.model_type == ModelType.LIGHTGBM

    def test_predict_not_loaded(self) -> None:
        predictor = MLPredictor()
        df = pd.DataFrame({"a": [1.0]})
        with pytest.raises(RuntimeError, match="未加载"):
            predictor.predict(df)

    def test_load_and_predict(
        self,
        trained_model: tuple[Path, list[str]],
    ) -> None:
        model_path, feature_cols = trained_model
        predictor = MLPredictor(
            model_type=ModelType.LIGHTGBM,
            feature_cols=feature_cols,
        )
        predictor.load(model_path)

        # 因子值越大，预测值应该越大（线性关系）
        df_low = pd.DataFrame({"factor_1": [-5.0], "factor_2": [-5.0]})
        df_high = pd.DataFrame({"factor_1": [5.0], "factor_2": [5.0]})
        score_low = predictor.predict(df_low).scores.iloc[0]
        score_high = predictor.predict(df_high).scores.iloc[0]
        assert score_high > score_low
