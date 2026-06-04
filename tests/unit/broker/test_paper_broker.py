"""PaperBroker 单元测试。"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from qs.broker.fees import FeeModel
from qs.broker.order import Order, OrderStatus
from qs.broker.paper_broker import PaperBroker
from qs.broker.slippage import FixedSlippage
from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe

_TS = datetime(2024, 6, 15, 10, 30, tzinfo=ZoneInfo("Asia/Shanghai"))


def _bar(close: float) -> MarketData:
    return MarketData(
        symbol=Symbol("600519"),
        timestamp=_TS,
        timeframe=Timeframe.DAY,
        open=close - 0.1,
        high=close + 0.2,
        low=close - 0.2,
        close=close,
        volume=100000.0,
    )


def _order(side: str, quantity: int = 100) -> Order:
    return Order(
        id=1,
        timestamp=_TS,
        symbol=Symbol("600519"),
        side=side,
        quantity=quantity,
        signal_reason="test",
    )


def _broker() -> PaperBroker:
    return PaperBroker(
        slippage=FixedSlippage(rate=0.001),
        fees=FeeModel(commission_rate=0.0003, stamp_duty_rate=0.001),
    )


class TestPaperBroker:
    def test_buy_trade(self) -> None:
        """买入成交：滑点加价。"""
        broker = _broker()
        trade = broker.submit(_order("buy"), _bar(10.0))
        assert trade.symbol == Symbol("600519")
        assert trade.side == "buy"
        # 滑点加价：10.0 * (1 + 0.001) = 10.01
        assert abs(trade.price - 10.01) < 0.01
        assert trade.quantity == 100

    def test_sell_trade(self) -> None:
        """卖出成交：滑点减价。"""
        broker = _broker()
        trade = broker.submit(_order("sell"), _bar(10.0))
        assert trade.side == "sell"
        # 滑点减价：10.0 * (1 - 0.001) = 9.99
        assert abs(trade.price - 9.99) < 0.01

    def test_commission_on_both_sides(self) -> None:
        """买卖都收佣金。"""
        broker = _broker()
        buy_trade = broker.submit(_order("buy"), _bar(10.0))
        sell_trade = broker.submit(_order("sell"), _bar(10.0))
        assert buy_trade.commission > 0
        assert sell_trade.commission > 0

    def test_stamp_duty_only_on_sell(self) -> None:
        """印花税只在卖出时收取。"""
        broker = _broker()
        buy_trade = broker.submit(_order("buy"), _bar(10.0))
        sell_trade = broker.submit(_order("sell"), _bar(10.0))
        assert buy_trade.stamp_duty == 0
        assert sell_trade.stamp_duty > 0

    def test_order_history(self) -> None:
        """submit 后 order_history 包含 FILLED 状态的 Order。"""
        broker = _broker()
        broker.submit(_order("buy"), _bar(10.0))
        assert len(broker.order_history) == 1
        assert broker.order_history[0].status == OrderStatus.FILLED

    def test_order_history_is_copy(self) -> None:
        """order_history 返回副本，不影响内部状态。"""
        broker = _broker()
        broker.submit(_order("buy"), _bar(10.0))
        history = broker.order_history
        history.clear()
        assert len(broker.order_history) == 1

    def test_multiple_orders(self) -> None:
        """多次提交记录在 order_history。"""
        broker = _broker()
        broker.submit(_order("buy"), _bar(10.0))
        broker.submit(_order("sell"), _bar(10.5))
        assert len(broker.order_history) == 2
        assert broker.order_history[0].status == OrderStatus.FILLED
        assert broker.order_history[1].status == OrderStatus.FILLED

    def test_filled_price_in_history(self) -> None:
        """order_history 中的 filled_price 等于成交价。"""
        broker = _broker()
        broker.submit(_order("buy"), _bar(10.0))
        assert broker.order_history[0].filled_price > 0
        assert abs(broker.order_history[0].filled_price - 10.01) < 0.01
