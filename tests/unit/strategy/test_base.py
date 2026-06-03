"""T4.2.1: Strategy 抽象基类单元测试。"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.trade import Trade
from qs.portfolio.view import PortfolioView
from qs.strategy.base import Strategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("510300")


def _bar(close: float = 10.0) -> MarketData:
    return MarketData(
        symbol=_SYMBOL,
        timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
        timeframe=Timeframe.DAY,
        open=9.9,
        high=10.2,
        low=9.8,
        close=close,
        volume=100000.0,
    )


class _ConcreteStrategy(Strategy):
    """测试用的具体策略。"""

    def __init__(self, action: str = "none", quantity: int | None = None) -> None:
        super().__init__()
        self._action = action
        self._quantity = quantity

    def on_bar(self, bar: MarketData) -> None:
        if self._action == "buy":
            self.buy("test buy", quantity=self._quantity)
        elif self._action == "sell":
            self.sell("test sell", quantity=self._quantity)


class TestStrategyABC:
    def test_cannot_instantiate(self) -> None:
        """TS-1: Strategy 是 ABC。"""
        with pytest.raises(TypeError):
            Strategy()  # type: ignore[abstract]


class TestBuySignal:
    def test_buy_produces_signal(self) -> None:
        """TS-2: buy 产生 Signal（direction=long, quantity>0）。"""
        strat = _ConcreteStrategy(action="buy", quantity=100)
        strat._current_bar = _bar()
        strat.on_bar(_bar())

        signals = strat.drain_signals()
        assert len(signals) == 1
        assert signals[0].direction == "long"
        assert signals[0].quantity == 100
        assert signals[0].reason == "test buy"


class TestSellSignal:
    def test_sell_produces_signal(self) -> None:
        """TS-3: sell 产生 Signal（quantity<0）。"""
        strat = _ConcreteStrategy(action="sell", quantity=100)
        strat._current_bar = _bar()
        strat.on_bar(_bar())

        signals = strat.drain_signals()
        assert len(signals) == 1
        assert signals[0].quantity == -100
        assert signals[0].reason == "test sell"


class TestDrainSignals:
    def test_drain_clears_queue(self) -> None:
        """TS-4: drain_signals 返回信号并清空队列。"""
        strat = _ConcreteStrategy(action="buy", quantity=100)
        strat._current_bar = _bar()
        strat.on_bar(_bar())

        signals1 = strat.drain_signals()
        assert len(signals1) == 1

        signals2 = strat.drain_signals()
        assert len(signals2) == 0


class TestAutoQuantity:
    def test_buy_auto_quantity(self) -> None:
        """TS-5: buy quantity=None 时自动计算。"""
        pf = Portfolio.create(initial_cash=100000.0)
        view = PortfolioView(pf)
        strat = _ConcreteStrategy(action="buy", quantity=None)
        strat._portfolio_view = view
        strat._current_bar = _bar(close=10.0)
        strat.on_bar(_bar(close=10.0))

        signals = strat.drain_signals()
        assert len(signals) == 1
        # cash=100000, 预扣0.5%手续费后 available=99500, price=10, qty=9900
        assert signals[0].quantity == 9900

    def test_sell_auto_quantity(self) -> None:
        """TS-6: sell quantity=None 时卖全部。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(
            Trade(
                order_id=1,
                timestamp=datetime(2024, 1, 1, tzinfo=_SHANGHAI),
                symbol=_SYMBOL,
                side="buy",
                price=10.0,
                quantity=500,
                commission=15.0,
                stamp_duty=0.0,
            )
        )
        view = PortfolioView(pf)

        strat = _ConcreteStrategy(action="sell", quantity=None)
        strat._portfolio_view = view
        strat._current_bar = _bar()
        strat.on_bar(_bar())

        signals = strat.drain_signals()
        assert len(signals) == 1
        assert signals[0].quantity == -500
