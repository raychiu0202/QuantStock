"""T3.2.3: Broker + SimulatedBroker 单元测试。"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from qs.broker.broker import Broker, SimulatedBroker
from qs.broker.fees import FeeModel
from qs.broker.order import Order
from qs.broker.slippage import FixedSlippage
from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe

_SHANGHAI = ZoneInfo("Asia/Shanghai")


def _bar(close: float = 10.0) -> MarketData:
    return MarketData(
        symbol=Symbol("510300"),
        timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
        timeframe=Timeframe.DAY,
        open=9.9,
        high=10.2,
        low=9.8,
        close=close,
        volume=100000.0,
    )


def _buy_order(quantity: int = 100) -> Order:
    return Order(
        id=1,
        timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
        symbol=Symbol("510300"),
        side="buy",
        quantity=quantity,
        signal_reason="test",
    )


class TestBrokerABC:
    def test_cannot_instantiate(self) -> None:
        """TS-4: Broker 是 ABC。"""
        with pytest.raises(TypeError):
            Broker()  # type: ignore[abstract]


class TestSimulatedBroker:
    def test_buy_fill_price_with_slippage(self) -> None:
        """TS-1: 买入撮合价含滑点。"""
        broker = SimulatedBroker(
            slippage=FixedSlippage(rate=0.001),
            fees=FeeModel(commission_rate=0.0003, stamp_duty_rate=0.001),
        )
        trade = broker.submit(_buy_order(), _bar(close=10.0))

        # fill_price = 10.0 * (1 + 0.001) = 10.01
        assert abs(trade.price - 10.01) < 0.001
        assert trade.side == "buy"
        assert trade.quantity == 100

    def test_sell_fill_price_with_slippage(self) -> None:
        """TS-2: 卖出撮合价含滑点。"""
        broker = SimulatedBroker(
            slippage=FixedSlippage(rate=0.001),
            fees=FeeModel(commission_rate=0.0003, stamp_duty_rate=0.001),
        )
        sell_order = Order(
            id=2,
            timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
            symbol=Symbol("510300"),
            side="sell",
            quantity=100,
            signal_reason="test",
        )
        trade = broker.submit(sell_order, _bar(close=10.0))

        # fill_price = 10.0 * (1 - 0.001) = 9.99
        assert abs(trade.price - 9.99) < 0.001

    def test_trade_contains_fees(self) -> None:
        """TS-3: Trade 含正确的 commission/stamp_duty。"""
        broker = SimulatedBroker(
            slippage=FixedSlippage(rate=0.0),  # 无滑点简化计算
            fees=FeeModel(commission_rate=0.0003, stamp_duty_rate=0.001),
        )

        # 买入：只有佣金
        buy_trade = broker.submit(_buy_order(), _bar(close=10.0))
        # commission = 10*100*0.0003 = 0.3
        assert abs(buy_trade.commission - 0.3) < 0.0001
        assert buy_trade.stamp_duty == 0.0

        # 卖出：佣金 + 印花税
        sell_order = Order(
            id=2,
            timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
            symbol=Symbol("510300"),
            side="sell",
            quantity=100,
            signal_reason="test",
        )
        sell_trade = broker.submit(sell_order, _bar(close=10.0))
        assert abs(sell_trade.commission - 0.3) < 0.0001
        assert abs(sell_trade.stamp_duty - 1.0) < 0.0001

    def test_order_symbol_matches(self) -> None:
        """订单和 bar 的 symbol 一致。"""
        broker = SimulatedBroker(
            slippage=FixedSlippage(),
            fees=FeeModel(),
        )
        trade = broker.submit(_buy_order(), _bar())
        assert trade.symbol == Symbol("510300")
