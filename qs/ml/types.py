"""ML 模块共享类型定义。

定义 ML 训练/预测流程中的数据结构。

依赖约束（architecture §5）：
    ml 可依赖 commons + market + storage + factor，不依赖策略/风控/回测等。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import pandas as pd

__all__ = ["ModelType", "MLConfig", "TrainingResult", "PredictionResult"]


class ModelType(Enum):
    """支持的模型类型。"""

    LIGHTGBM = "lightgbm"
    XGBOOST = "xgboost"


@dataclass(frozen=True)
class MLConfig:
    """ML 训练配置。

    Attributes:
        model_type:       模型类型（LightGBM / XGBoost）。
        target_column:    目标列名（标签）。
        feature_columns:  特征列名列表。
        forward_period:   前瞻收益窗口（用于生成标签）。
        train_ratio:      训练集比例。
        val_ratio:        验证集比例。
        test_ratio:       测试集比例。
        random_seed:      随机种子。
        n_estimators:     最大树数量。
        learning_rate:    学习率。
        max_depth:        最大深度（-1 = 不限）。
    """

    model_type: ModelType = ModelType.LIGHTGBM
    target_column: str = "label"
    feature_columns: list[str] = field(default_factory=list)
    forward_period: int = 20
    train_ratio: float = 0.6
    val_ratio: float = 0.2
    test_ratio: float = 0.2
    random_seed: int = 42
    n_estimators: int = 200
    learning_rate: float = 0.05
    max_depth: int = -1


@dataclass(frozen=True)
class TrainingResult:
    """训练结果。

    Attributes:
        model_type:     模型类型。
        train_score:    训练集评分。
        val_score:      验证集评分。
        test_score:     测试集评分。
        n_train:        训练样本数。
        n_val:          验证样本数。
        n_test:         测试样本数。
        feature_importance: 特征重要性 dict。
        model_path:     模型保存路径（可选）。
    """

    model_type: ModelType
    train_score: float
    val_score: float
    test_score: float
    n_train: int
    n_val: int
    n_test: int
    feature_importance: dict[str, float] = field(default_factory=dict)
    model_path: str | None = None


@dataclass(frozen=True)
class PredictionResult:
    """预测结果。

    Attributes:
        scores:     预测分数 Series（索引与输入对齐）。
        model_type: 使用的模型类型。
    """

    scores: pd.Series
    model_type: ModelType
