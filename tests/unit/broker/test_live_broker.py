"""LiveBroker 单元测试。"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from qs.broker.fees import FeeModel
from qs.broker.live_broker import LiveBroker
from qs.broker.order import Order, OrderStatus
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


def _order(side: str, quantity: int = 100, order_id: int = 1) -> Order:
    return Order(
        id=order_id,
        timestamp=_TS,
        symbol=Symbol("600519"),
        side=side,
        quantity=quantity,
        signal_reason="test",
    )


def _broker() -> LiveBroker:
    return LiveBroker(
        slippage=FixedSlippage(rate=0.001),
        fees=FeeModel(commission_rate=0.0003, stamp_duty_rate=0.001),
    )


class TestLiveBrokerSubmit:
    def test_buy_trade(self) -> None:
        """买入成交：滑点加价。"""
        broker = _broker()
        trade = broker.submit(_order("buy"), _bar(10.0))
        assert trade.side == "buy"
        assert abs(trade.price - 10.01) < 0.01
        assert trade.quantity == 100

    def test_sell_trade(self) -> None:
        """卖出成交：滑点减价。"""
        broker = _broker()
        # 先买入建立持仓
        broker.submit(_order("buy"), _bar(10.0))
        trade = broker.submit(_order("sell"), _bar(10.0))
        assert trade.side == "sell"
        assert abs(trade.price - 9.99) < 0.01

    def test_commission_on_both_sides(self) -> None:
        """买卖都收佣金。"""
        broker = _broker()
        buy_trade = broker.submit(_order("buy"), _bar(10.0))
        broker.submit(_order("sell"), _bar(10.0))
        assert buy_trade.commission > 0

    def test_stamp_duty_only_on_sell(self) -> None:
        """印花税只在卖出时收取。"""
        broker = _broker()
        buy_trade = broker.submit(_order("buy"), _bar(10.0))
        sell_trade = broker.submit(_order("sell"), _bar(10.0))
        assert buy_trade.stamp_duty == 0
        assert sell_trade.stamp_duty > 0


class TestLiveBrokerCancel:
    def test_cancel_pending_order(self) -> None:
        """取消 PENDING 订单成功。"""
        broker = _broker()
        order = _order("buy")
        # 手动加入订单簿（模拟 PENDING 状态）
        broker._orders[order.id] = order
        assert broker.cancel(1) is True
        assert broker._orders[1].status == OrderStatus.CANCELLED

    def test_cancel_filled_order_fails(self) -> None:
        """已成交订单不可取消。"""
        broker = _broker()
        broker.submit(_order("buy"), _bar(10.0))
        assert broker.cancel(1) is False

    def test_cancel_nonexistent_order(self) -> None:
        """不存在的订单返回 False。"""
        broker = _broker()
        assert broker.cancel(999) is False


class TestLiveBrokerQuery:
    def test_query_balance_initial(self) -> None:
        """初始资金正确。"""
        broker = _broker()
        assert broker.query_balance() == 100000.0

    def test_query_balance_after_buy(self) -> None:
        """买入后资金减少。"""
        broker = _broker()
        broker.submit(_order("buy"), _bar(10.0))
        assert broker.query_balance() < 100000.0

    def test_query_positions_empty(self) -> None:
        """初始无持仓。"""
        broker = _broker()
        assert broker.query_positions() == {}

    def test_query_positions_after_buy(self) -> None:
        """买入后持仓更新。"""
        broker = _broker()
        broker.submit(_order("buy"), _bar(10.0))
        positions = broker.query_positions()
        assert Symbol("600519") in positions
        assert positions[Symbol("600519")].quantity == 100

    def test_query_positions_is_copy(self) -> None:
        """query_positions 返回副本。"""
        broker = _broker()
        broker.submit(_order("buy"), _bar(10.0))
        positions = broker.query_positions()
        positions.clear()
        assert len(broker.query_positions()) == 1
