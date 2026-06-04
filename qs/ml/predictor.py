"""ML 预测器——加载模型 + 打分。

依赖约束：仅依赖 qs.ml.types + joblib + pandas/numpy。
"""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from qs.ml.types import ModelType, PredictionResult

__all__ = ["MLPredictor"]


class MLPredictor:
    """ML 模型预测器。

    加载训练好的模型，对数据打分。

    Args:
        model:         已训练的模型对象（或通过 load() 加载）。
        model_type:    模型类型。
        feature_cols:  特征列名列表。
    """

    def __init__(
        self,
        model: object | None = None,
        model_type: ModelType = ModelType.LIGHTGBM,
        feature_cols: list[str] | None = None,
    ) -> None:
        self._model = model
        self._model_type = model_type
        self._feature_cols = feature_cols or []

    def load(self, path: Path) -> None:
        """从文件加载模型。"""
        self._model = joblib.load(path)

    def predict(self, df: pd.DataFrame) -> PredictionResult:
        """对 DataFrame 打分。

        Args:
            df: 包含特征列的 DataFrame。

        Returns:
            PredictionResult。
        """
        if self._model is None:
            raise RuntimeError("模型未加载")
        X = df[self._feature_cols].values
        scores = self._predict_raw(X)
        return PredictionResult(
            scores=pd.Series(scores, index=df.index),
            model_type=self._model_type,
        )

    def _predict_raw(self, X: np.ndarray) -> np.ndarray:
        """底层预测。"""
        if self._model_type == ModelType.LIGHTGBM:
            return np.asarray(self._model.predict(X))  # type: ignore[union-attr]
        else:
            import xgboost as xgb

            dmatrix = xgb.DMatrix(X)
            return np.asarray(self._model.predict(dmatrix))  # type: ignore[union-attr]
