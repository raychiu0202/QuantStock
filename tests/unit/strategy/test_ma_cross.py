"""T4.2.2: MACrossStrategy 单元测试。"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.trade import Trade
from qs.portfolio.view import PortfolioView
from qs.strategy.builtin.ma_cross import MACrossStrategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("510300")


def _bar(close: float, day: int = 1) -> MarketData:
    return MarketData(
        symbol=_SYMBOL,
        timestamp=datetime(2024, 1, day, tzinfo=_SHANGHAI),
        timeframe=Timeframe.DAY,
        open=close - 0.1,
        high=close + 0.2,
        low=close - 0.2,
        close=close,
        volume=100000.0,
    )


def _setup_strategy(fast: int = 2, slow: int = 3, cash: float = 100000.0) -> MACrossStrategy:
    """创建带 PortfolioView 的策略。"""
    strat = MACrossStrategy(fast_period=fast, slow_period=slow)
    strat._portfolio_view = PortfolioView(Portfolio.create(initial_cash=cash))
    strat.on_start()
    return strat


class TestValidation:
    def test_fast_ge_slow_raises(self) -> None:
        """TS-1: fast >= slow 抛 ValueError。"""
        with pytest.raises(ValueError):
            MACrossStrategy(fast_period=20, slow_period=5)

    def test_fast_eq_slow_raises(self) -> None:
        with pytest.raises(ValueError):
            MACrossStrategy(fast_period=10, slow_period=10)


class TestWarmUp:
    def test_no_signal_during_warmup(self) -> None:
        """TS-2: warm-up 期间不产生信号。"""
        strat = _setup_strategy()
        prices = [10.0, 11.0]  # 只有 2 根，slow(3) 还没 ready
        for i, price in enumerate(prices, start=1):
            bar = _bar(price, i)
            strat._current_bar = bar
            strat.on_bar(bar)
        assert len(strat.drain_signals()) == 0


class TestGoldenCross:
    def test_golden_cross_buy(self) -> None:
        """TS-3: 金叉产生 buy 信号。"""
        strat = _setup_strategy()

        # 先跌后涨 → 金叉
        prices = [10.0, 9.0, 8.0, 9.0, 10.0]
        for i, price in enumerate(prices, start=1):
            bar = _bar(price, i)
            strat._current_bar = bar
            strat.on_bar(bar)

        signals = strat.drain_signals()
        buy_signals = [s for s in signals if s.quantity > 0]
        assert len(buy_signals) >= 1

    def test_reason_contains_description(self) -> None:
        """TS-5: reason 含交叉描述。"""
        strat = _setup_strategy()

        prices = [10.0, 9.0, 8.0, 9.0, 10.0]
        for i, price in enumerate(prices, start=1):
            bar = _bar(price, i)
            strat._current_bar = bar
            strat.on_bar(bar)

        signals = strat.drain_signals()
        assert any("金叉" in s.reason for s in signals if s.quantity > 0)


class TestDeathCross:
    def test_death_cross_sell(self) -> None:
        """TS-4: 死叉产生 sell 信号。"""
        strat = _setup_strategy()
        # 预设持仓，让 sell 有量可卖
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(
            Trade(
                order_id=1,
                timestamp=datetime(2024, 1, 1, tzinfo=_SHANGHAI),
                symbol=_SYMBOL,
                side="buy",
                price=10.0,
                quantity=100,
                commission=3.0,
                stamp_duty=0.0,
            )
        )
        strat._portfolio_view = PortfolioView(pf)

        # 先涨后跌 → 金叉 + 死叉
        prices = [8.0, 9.0, 10.0, 11.0, 9.0, 8.0, 7.0]
        for i, price in enumerate(prices, start=1):
            bar = _bar(price, i)
            strat._current_bar = bar
            strat.on_bar(bar)

        signals = strat.drain_signals()
        sell_signals = [s for s in signals if s.quantity < 0]
        assert len(sell_signals) >= 1
