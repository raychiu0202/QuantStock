"""多股截面 ML 训练器——全市场打分 + Top-N 选股。

CrossSectionalTrainer 从面板数据（Panel）中训练 ML 模型，
对全市场股票打分，输出 Top-N 推荐列表。

依赖约束：仅依赖 qs.ml + qs.factor + pandas/numpy。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from qs.ml.dataset import Dataset, DatasetBuilder
from qs.ml.trainer import MLTrainer
from qs.ml.types import MLConfig, TrainingResult

__all__ = ["CrossSectionalTrainer", "StockScore"]


@dataclass(frozen=True)
class StockScore:
    """单只股票的 ML 评分。

    Attributes:
        symbol: 标的代码。
        score:  ML 预测分数。
        rank:   排名（1=最高）。
    """

    symbol: str
    score: float
    rank: int


class CrossSectionalTrainer:
    """多股截面 ML 训练器。

    训练流程：
    1. 从面板数据中提取特征 + 标签
    2. 按时间顺序切分 train/val/test
    3. 训练 LightGBM/XGBoost
    4. 对最新截面数据打分，输出 Top-N

    Args:
        config: ML 训练配置。
    """

    def __init__(self, config: MLConfig | None = None) -> None:
        self._config = config or MLConfig()
        self._trainer = MLTrainer(self._config)
        self._trained = False

    @property
    def config(self) -> MLConfig:
        return self._config

    @property
    def is_trained(self) -> bool:
        return self._trained

    def prepare_dataset(
        self,
        panel_df: pd.DataFrame,
        return_col: str = "forward_return",
    ) -> Dataset:
        """从面板数据构建训练数据集。

        Args:
            panel_df:  面板 DataFrame（含 symbol/date/因子列/forward_return）。
            return_col: 标签列名。

        Returns:
            Dataset。
        """
        cfg = self._config
        feature_cols = cfg.feature_columns
        target_col = cfg.target_column

        df = panel_df.copy()

        # 重命名目标列
        if return_col != target_col and return_col in df.columns:
            df = df.rename(columns={return_col: target_col})

        # 去掉 NaN
        all_cols = [c for c in feature_cols if c in df.columns]
        all_cols.append(target_col)
        df = df.dropna(subset=[c for c in all_cols if c in df.columns])

        builder = DatasetBuilder(cfg)
        return builder.split_time_series(df)

    def train(self, panel_df: pd.DataFrame) -> TrainingResult:
        """训练截面 ML 模型。

        Args:
            panel_df: 面板 DataFrame。

        Returns:
            TrainingResult。
        """
        dataset = self.prepare_dataset(panel_df)
        result = self._trainer.train(dataset)
        self._trained = True
        return result

    def score(
        self,
        panel_df: pd.DataFrame,
        date_col: str = "date",
        top_n: int = 10,
    ) -> list[StockScore]:
        """对最新截面的所有股票打分。

        Args:
            panel_df: 面板 DataFrame。
            date_col: 日期列名。
            top_n:    返回前 N 只股票。

        Returns:
            StockScore 列表（按 score 降序）。
        """
        if not self._trained:
            raise RuntimeError("模型未训练，请先调用 train()")

        cfg = self._config
        feature_cols = cfg.feature_columns

        # 取最新日期截面
        if date_col in panel_df.columns:
            latest_date = panel_df[date_col].max()
            latest = panel_df[panel_df[date_col] == latest_date].copy()
        else:
            latest = panel_df.tail(100).copy()  # fallback

        if latest.empty:
            return []

        # 预测
        features = latest[feature_cols].dropna()
        if features.empty:
            return []

        X = features.values
        preds = self._trainer._predict(self._trainer.model, X)
        pred_series = pd.Series(preds, index=features.index)

        # 构建评分
        symbols = latest.loc[features.index, "symbol"] if "symbol" in latest.columns else None

        scores: list[StockScore] = []
        for i, (_idx, score_val) in enumerate(pred_series.items()):
            sym = str(symbols.iloc[i]) if symbols is not None else f"stock_{i}"
            scores.append(StockScore(symbol=sym, score=float(score_val), rank=0))

        # 按分数降序排序 + 排名
        scores.sort(key=lambda s: s.score, reverse=True)
        ranked = [
            StockScore(symbol=s.symbol, score=s.score, rank=i + 1) for i, s in enumerate(scores)
        ]

        return ranked[:top_n]

    def save(self, path: Path) -> None:
        """保存模型。"""
        self._trainer.save(path)

    def load(self, path: Path) -> None:
        """加载模型。"""
        self._trainer.load(path)
        self._trained = True
