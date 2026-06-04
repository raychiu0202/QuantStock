"""MLTopNStrategy 测试。"""

from __future__ import annotations

from unittest.mock import MagicMock
from zoneinfo import ZoneInfo

import pandas as pd

from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe
from qs.ml.cross_sectional_trainer import StockScore
from qs.portfolio.view import PortfolioView
from qs.strategy.builtin.ml_top_n import MLTopNStrategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")


def _make_bar(symbol: str = "600519") -> MarketData:
    return MarketData(
        symbol=Symbol(symbol),
        timestamp=pd.Timestamp("2024-01-02", tz=_SHANGHAI),
        timeframe=Timeframe.DAY,
        open=10.0,
        high=10.2,
        low=9.8,
        close=10.0,
        volume=100000.0,
    )


def _make_pv(cash: float = 100000.0, positions: dict | None = None) -> MagicMock:
    pv = MagicMock(spec=PortfolioView)
    pv.cash = cash
    pv.positions = positions or {}
    return pv


class TestMLTopNStrategy:
    def test_init(self) -> None:
        strat = MLTopNStrategy(n_stocks=5, rebalance_days=10)
        assert strat.n_stocks == 5
        assert strat.rebalance_days == 10

    def test_set_scores(self) -> None:
        strat = MLTopNStrategy(n_stocks=3)
        scores = [
            StockScore(symbol="600519", score=0.1, rank=1),
            StockScore(symbol="000858", score=0.05, rank=2),
            StockScore(symbol="601318", score=0.03, rank=3),
            StockScore(symbol="000001", score=0.02, rank=4),
        ]
        strat.set_scores(scores)
        assert strat.current_top == {"600519", "000858", "601318"}

    def test_rebalance_buys_new(self) -> None:
        strat = MLTopNStrategy(n_stocks=2, rebalance_days=1)
        strat.on_start()

        scores = [
            StockScore(symbol="600519", score=0.1, rank=1),
            StockScore(symbol="000858", score=0.05, rank=2),
        ]
        strat.set_scores(scores)
        strat._portfolio_view = _make_pv(cash=200000.0)

        # 第 1 个 bar（rebalance_days=1，所以每个 bar 都触发）
        bar = _make_bar()
        strat._current_bar = bar
        strat.on_bar(bar)
        signals = strat.drain_signals()
        buy_signals = [s for s in signals if s.quantity > 0]
        assert len(buy_signals) == 2

    def test_no_rebalance_before_interval(self) -> None:
        strat = MLTopNStrategy(n_stocks=2, rebalance_days=5)
        strat.on_start()

        scores = [
            StockScore(symbol="600519", score=0.1, rank=1),
        ]
        strat.set_scores(scores)
        strat._portfolio_view = _make_pv(cash=100000.0)

        # 前 4 个 bar 不触发
        for _ in range(4):
            bar = _make_bar()
            strat._current_bar = bar
            strat.on_bar(bar)
        signals = strat.drain_signals()
        assert len(signals) == 0

    def test_sell_removed_from_top(self) -> None:
        strat = MLTopNStrategy(n_stocks=1, rebalance_days=1)
        strat.on_start()

        # 初始持有 600519
        pv = _make_pv()
        pv.position_quantity = 100
        pv.positions = {Symbol("600519"): MagicMock(quantity=100)}
        strat._portfolio_view = pv

        # 新的 top 只包含 000858
        scores = [StockScore(symbol="000858", score=0.1, rank=1)]
        strat.set_scores(scores)

        bar = _make_bar()
        strat._current_bar = bar
        strat.on_bar(bar)
        signals = strat.drain_signals()
        # 应有卖出信号（quantity < 0）
        sell_signals = [s for s in signals if s.quantity < 0]
        assert len(sell_signals) > 0
