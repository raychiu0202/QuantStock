"""ML 训练器——LightGBM / XGBoost 训练 + early stopping。

依赖约束：仅依赖 qs.ml.types + qs.ml.dataset + lightgbm/xgboost/sklearn。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np

from qs.ml.dataset import Dataset
from qs.ml.types import MLConfig, ModelType, TrainingResult

__all__ = ["MLTrainer"]


def _to_np(arr: Any) -> np.ndarray:
    """确保转为 numpy ndarray。"""
    return np.asarray(arr)


class MLTrainer:
    """ML 模型训练器。

    支持 LightGBM 和 XGBoost，内置 early stopping。

    Args:
        config: ML 训练配置。
    """

    def __init__(self, config: MLConfig | None = None) -> None:
        self._config = config or MLConfig()
        self._model: Any = None

    @property
    def config(self) -> MLConfig:
        return self._config

    @property
    def model(self) -> Any:
        if self._model is None:
            raise RuntimeError("模型未训练，请先调用 train()")
        return self._model

    def train(self, dataset: Dataset) -> TrainingResult:
        """训练模型。

        Args:
            dataset: 已切分的数据集。

        Returns:
            TrainingResult。
        """
        cfg = self._config
        feature_cols = cfg.feature_columns
        target_col = cfg.target_column

        X_train = _to_np(dataset.train[feature_cols].values)
        y_train = _to_np(dataset.train[target_col].values)
        X_val = _to_np(dataset.val[feature_cols].values)
        y_val = _to_np(dataset.val[target_col].values)
        X_test = _to_np(dataset.test[feature_cols].values)
        y_test = _to_np(dataset.test[target_col].values)

        if cfg.model_type == ModelType.LIGHTGBM:
            model = self._train_lightgbm(X_train, y_train, X_val, y_val)
        else:
            model = self._train_xgboost(X_train, y_train, X_val, y_val)

        self._model = model

        # 评估
        train_score = self._score(model, X_train, y_train)
        val_score = self._score(model, X_val, y_val)
        test_score = self._score(model, X_test, y_test)

        # 特征重要性
        importance = self._get_importance(model, feature_cols)

        return TrainingResult(
            model_type=cfg.model_type,
            train_score=train_score,
            val_score=val_score,
            test_score=test_score,
            n_train=dataset.n_train,
            n_val=dataset.n_val,
            n_test=dataset.n_test,
            feature_importance=importance,
        )

    def save(self, path: Path) -> Path:
        """保存模型到文件。"""
        if self._model is None:
            raise RuntimeError("没有可保存的模型")
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self._model, path)
        return path

    def load(self, path: Path) -> None:
        """从文件加载模型。"""
        self._model = joblib.load(path)

    def _train_lightgbm(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_val: np.ndarray,
        y_val: np.ndarray,
    ) -> Any:
        import lightgbm as lgb

        cfg = self._config
        params: dict[str, Any] = {
            "objective": "regression",
            "metric": "rmse",
            "learning_rate": cfg.learning_rate,
            "seed": cfg.random_seed,
            "verbose": -1,
        }
        if cfg.max_depth > 0:
            params["max_depth"] = cfg.max_depth

        train_data = lgb.Dataset(X_train, label=y_train)
        val_data = lgb.Dataset(X_val, label=y_val, reference=train_data)

        model = lgb.train(
            params,
            train_data,
            num_boost_round=cfg.n_estimators,
            valid_sets=[val_data],
            callbacks=[lgb.early_stopping(stopping_rounds=20, verbose=False)],
        )
        return model

    def _train_xgboost(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_val: np.ndarray,
        y_val: np.ndarray,
    ) -> Any:
        import xgboost as xgb

        cfg = self._config
        params: dict[str, Any] = {
            "objective": "reg:squarederror",
            "learning_rate": cfg.learning_rate,
            "seed": cfg.random_seed,
            "verbosity": 0,
        }
        if cfg.max_depth > 0:
            params["max_depth"] = cfg.max_depth

        train_data = xgb.DMatrix(X_train, label=y_train)
        val_data = xgb.DMatrix(X_val, label=y_val)

        model = xgb.train(
            params,
            train_data,
            num_boost_round=cfg.n_estimators,
            evals=[(val_data, "val")],
            early_stopping_rounds=20,
            verbose_eval=False,
        )
        return model

    def _score(self, model: Any, X: np.ndarray, y: np.ndarray) -> float:
        """计算 R² 分数。"""
        from sklearn.metrics import r2_score

        preds = self._predict(model, X)
        if preds is None or len(preds) == 0:
            return 0.0
        return float(r2_score(y, preds))

    def _predict(self, model: Any, X: np.ndarray) -> np.ndarray:
        preds: Any
        if self._config.model_type == ModelType.LIGHTGBM:
            preds = model.predict(X)
        else:
            import xgboost as xgb

            dmatrix = xgb.DMatrix(X)
            preds = model.predict(dmatrix)
        return np.asarray(preds)

    def _get_importance(
        self,
        model: Any,
        feature_cols: list[str],
    ) -> dict[str, float]:
        try:
            if self._config.model_type == ModelType.LIGHTGBM:
                raw: Any = model.feature_importance(importance_type="gain")
            else:
                raw_dict: Any = model.get_score(importance_type="gain")
                # xgboost returns dict with f0, f1, ... keys
                importance = {}
                for i, col in enumerate(feature_cols):
                    importance[col] = float(raw_dict.get(f"f{i}", 0))
                return importance
            arr = np.array(raw, dtype=float)
            total = arr.sum()
            if total > 0:
                arr = arr / total
            return dict(zip(feature_cols, arr.tolist(), strict=True))
        except (AttributeError, Exception):
            return {}
