"""集成测试 — ML 管道全流程：因子 → 训练 → 预测 → 评估。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from qs.factor.builtin import BUILTIN_FACTORS
from qs.factor.engine import FactorEngine
from qs.ml.dataset import DatasetBuilder
from qs.ml.feature_importance import FeatureImportance
from qs.ml.predictor import MLPredictor
from qs.ml.trainer import MLTrainer
from qs.ml.types import MLConfig, ModelType


@pytest.fixture()
def factor_df() -> pd.DataFrame:
    """含因子列的合成数据。"""
    np.random.seed(42)
    n = 200
    close = 10.0 + np.cumsum(np.random.randn(n) * 0.1)
    df = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=n).strftime("%Y-%m-%d"),
            "open": close - 0.05,
            "high": close + 0.15,
            "low": close - 0.15,
            "close": close,
            "volume": [100000.0] * n,
        }
    )
    engine = FactorEngine(BUILTIN_FACTORS)
    return engine.compute(df)


class TestMLPipeline:
    """全流程：因子 → 数据集构建 → 训练 → 预测 → 特征分析。"""

    def test_lightgbm_pipeline(self, factor_df: pd.DataFrame, tmp_path: Path) -> None:
        ohlcv_cols = {"date", "open", "high", "low", "close", "volume"}
        factor_cols = [c for c in factor_df.columns if c not in ohlcv_cols]

        cfg = MLConfig(
            model_type=ModelType.LIGHTGBM,
            feature_columns=factor_cols,
            forward_period=10,
            n_estimators=30,
            learning_rate=0.1,
        )

        # 1. 构建数据集
        builder = DatasetBuilder(cfg)
        dataset = builder.prepare(factor_df, binary=False)
        assert dataset.n_train > 0
        assert dataset.n_val > 0
        assert dataset.n_test > 0

        # 2. 训练
        trainer = MLTrainer(cfg)
        result = trainer.train(dataset)
        assert result.model_type == ModelType.LIGHTGBM
        assert result.train_score != 0  # 至少跑通了

        # 3. 保存/加载
        model_path = tmp_path / "model.lgb"
        trainer.save(model_path)
        assert model_path.exists()

        # 4. 预测
        predictor = MLPredictor(
            model_type=ModelType.LIGHTGBM,
            feature_cols=factor_cols,
        )
        predictor.load(model_path)
        test_data = factor_df[factor_cols].dropna().tail(5)
        pred = predictor.predict(test_data)
        assert len(pred.scores) == 5

        # 5. 特征重要性
        imp_df = FeatureImportance.to_dataframe(result)
        assert not imp_df.empty
        top = FeatureImportance.top_features(result, n=5)
        assert len(top) == 5

    def test_xgboost_pipeline(self, factor_df: pd.DataFrame, tmp_path: Path) -> None:
        ohlcv_cols = {"date", "open", "high", "low", "close", "volume"}
        factor_cols = [c for c in factor_df.columns if c not in ohlcv_cols]

        cfg = MLConfig(
            model_type=ModelType.XGBOOST,
            feature_columns=factor_cols,
            forward_period=10,
            n_estimators=30,
            learning_rate=0.1,
        )

        builder = DatasetBuilder(cfg)
        dataset = builder.prepare(factor_df, binary=False)

        trainer = MLTrainer(cfg)
        result = trainer.train(dataset)
        assert result.model_type == ModelType.XGBOOST

        # 保存/加载
        model_path = tmp_path / "model.xgb"
        trainer.save(model_path)

        predictor = MLPredictor(
            model_type=ModelType.XGBOOST,
            feature_cols=factor_cols,
        )
        predictor.load(model_path)
        test_data = factor_df[factor_cols].dropna().tail(5)
        pred = predictor.predict(test_data)
        assert len(pred.scores) == 5
