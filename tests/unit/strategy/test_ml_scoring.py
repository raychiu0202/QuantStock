"""MLScoringStrategy 测试。"""

from __future__ import annotations

from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe
from qs.ml.dataset import DatasetBuilder
from qs.ml.trainer import MLTrainer
from qs.ml.types import MLConfig, ModelType
from qs.strategy.builtin.ml_scoring import MLScoringStrategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")


def _train_and_save(tmp_path: Path) -> Path:
    """训练一个小模型并保存。"""
    np.random.seed(42)
    n = 200
    df = pd.DataFrame(
        {
            "close": 10.0 + np.cumsum(np.random.randn(n) * 0.1),
            "f1": np.random.randn(n),
            "f2": np.random.randn(n),
        }
    )
    cfg = MLConfig(
        model_type=ModelType.LIGHTGBM,
        feature_columns=["f1", "f2"],
        forward_period=5,
        n_estimators=20,
    )
    builder = DatasetBuilder(cfg)
    dataset = builder.prepare(df, binary=False)
    trainer = MLTrainer(cfg)
    trainer.train(dataset)
    model_path = tmp_path / "model.lgb"
    trainer.save(model_path)
    return model_path


def _make_bar(close: float = 10.0) -> MarketData:
    return MarketData(
        symbol=Symbol("600519"),
        timestamp=pd.Timestamp("2024-01-02", tz=_SHANGHAI),
        timeframe=Timeframe.DAY,
        open=close - 0.1,
        high=close + 0.2,
        low=close - 0.2,
        close=close,
        volume=100000.0,
    )


class TestMLScoringStrategy:
    def test_init(self, tmp_path: Path) -> None:
        model_path = _train_and_save(tmp_path)
        strat = MLScoringStrategy(
            model_path=model_path,
            feature_cols=["f1", "f2"],
            buy_threshold=0.02,
            sell_threshold=-0.02,
        )
        assert strat._buy_threshold == 0.02

    def test_buy_signal(self, tmp_path: Path) -> None:
        model_path = _train_and_save(tmp_path)
        strat = MLScoringStrategy(
            model_path=model_path,
            feature_cols=["f1", "f2"],
            buy_threshold=0.0,
        )
        strat.on_start()
        bar = _make_bar()
        strat._current_bar = bar
        # 注入 portfolio_view 让 buy() 能计算数量
        from unittest.mock import MagicMock

        from qs.portfolio.view import PortfolioView

        pv = MagicMock(spec=PortfolioView)
        pv.cash = 100000.0
        strat._portfolio_view = pv
        # 注入高分数
        strat.set_current_score(0.05)
        strat.on_bar(bar)
        signals = strat.drain_signals()
        assert any(s.quantity > 0 for s in signals)

    def test_sell_signal(self, tmp_path: Path) -> None:
        model_path = _train_and_save(tmp_path)
        strat = MLScoringStrategy(
            model_path=model_path,
            feature_cols=["f1", "f2"],
            sell_threshold=0.0,
        )
        strat.on_start()
        bar = _make_bar()
        strat._current_bar = bar
        from unittest.mock import MagicMock

        from qs.portfolio.view import PortfolioView

        pv = MagicMock(spec=PortfolioView)
        pv.cash = 100000.0
        pv.position_quantity = 1000
        strat._portfolio_view = pv
        # 注入低分数
        strat.set_current_score(-0.05)
        strat.on_bar(bar)
        signals = strat.drain_signals()
        assert any(s.quantity < 0 for s in signals)

    def test_no_signal_at_zero(self, tmp_path: Path) -> None:
        model_path = _train_and_save(tmp_path)
        strat = MLScoringStrategy(
            model_path=model_path,
            feature_cols=["f1", "f2"],
            buy_threshold=0.1,
            sell_threshold=-0.1,
        )
        strat.on_start()
        bar = _make_bar()
        strat._current_bar = bar
        strat.on_bar(bar)
        strat.set_current_score(0.0)
        strat.on_bar(bar)
        signals = strat.drain_signals()
        assert all(s.quantity == 0 for s in signals) or len(signals) == 0
