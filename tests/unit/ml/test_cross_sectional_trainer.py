"""CrossSectionalTrainer 多股 ML 测试。"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from qs.ml.cross_sectional_trainer import CrossSectionalTrainer, StockScore
from qs.ml.types import MLConfig, ModelType


def _make_panel(n_dates: int = 40, n_stocks: int = 30, seed: int = 42) -> pd.DataFrame:
    """构造合成面板数据。"""
    np.random.seed(seed)
    rows = []
    for d in range(n_dates):
        date = pd.Timestamp("2024-01-01") + pd.Timedelta(days=d)
        for s in range(n_stocks):
            f1 = np.random.randn()
            f2 = np.random.randn()
            # label 与 f1 正相关
            label = 0.3 * f1 + 0.1 * f2 + np.random.randn() * 0.2
            rows.append(
                {
                    "date": date,
                    "symbol": f"stock_{s:03d}",
                    "f1": f1,
                    "f2": f2,
                    "label": label,
                }
            )
    return pd.DataFrame(rows)


def _make_config() -> MLConfig:
    return MLConfig(
        model_type=ModelType.LIGHTGBM,
        feature_columns=["f1", "f2"],
        target_column="label",
        n_estimators=30,
        learning_rate=0.1,
        train_ratio=0.6,
        val_ratio=0.2,
        test_ratio=0.2,
    )


class TestStockScore:
    def test_fields(self) -> None:
        s = StockScore(symbol="600519", score=0.5, rank=1)
        assert s.symbol == "600519"
        assert s.score == pytest.approx(0.5)
        assert s.rank == 1


class TestCrossSectionalTrainer:
    def test_prepare_dataset(self) -> None:
        panel = _make_panel()
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)
        dataset = trainer.prepare_dataset(panel, return_col="label")

        assert dataset.n_train > 0
        assert dataset.n_val > 0
        assert dataset.n_test > 0

    def test_train(self) -> None:
        panel = _make_panel()
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)
        result = trainer.train(panel)

        assert result.model_type == ModelType.LIGHTGBM
        assert result.n_train > 0
        assert trainer.is_trained

    def test_score(self) -> None:
        panel = _make_panel()
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)
        trainer.train(panel)

        scores = trainer.score(panel, top_n=5)
        assert len(scores) == 5
        assert all(isinstance(s, StockScore) for s in scores)
        # 排名应递增
        assert scores[0].rank == 1
        assert scores[4].rank == 5

    def test_score_not_trained(self) -> None:
        panel = _make_panel()
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)

        with pytest.raises(RuntimeError, match="未训练"):
            trainer.score(panel)

    def test_save_and_load(self, tmp_path) -> None:
        panel = _make_panel()
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)
        trainer.train(panel)

        model_path = tmp_path / "cross_model.joblib"
        trainer.save(model_path)
        assert model_path.exists()

        trainer2 = CrossSectionalTrainer(cfg)
        trainer2.load(model_path)
        assert trainer2.is_trained

        scores = trainer2.score(panel, top_n=3)
        assert len(scores) == 3

    def test_score_empty_panel(self) -> None:
        panel = pd.DataFrame({"date": [], "symbol": [], "f1": [], "f2": [], "label": []})
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)
        trainer.train(_make_panel())  # 先训练

        scores = trainer.score(panel, top_n=5)
        assert scores == []

    def test_train_xgboost(self) -> None:
        panel = _make_panel()
        cfg = MLConfig(
            model_type=ModelType.XGBOOST,
            feature_columns=["f1", "f2"],
            target_column="label",
            n_estimators=30,
            learning_rate=0.1,
        )
        trainer = CrossSectionalTrainer(cfg)
        result = trainer.train(panel)
        assert result.model_type == ModelType.XGBOOST
