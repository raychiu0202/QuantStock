"""Order + OrderStatus 单元测试。"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from qs.broker.order import Order, OrderStatus
from qs.commons.types import Symbol

_TS = datetime(2024, 1, 15, tzinfo=ZoneInfo("Asia/Shanghai"))


class TestOrderStatus:
    def test_all_statuses(self) -> None:
        assert OrderStatus.PENDING.value == "pending"
        assert OrderStatus.FILLED.value == "filled"
        assert OrderStatus.PARTIALLY_FILLED.value == "partially_filled"
        assert OrderStatus.CANCELLED.value == "cancelled"
        assert OrderStatus.REJECTED.value == "rejected"


class TestOrderDefaults:
    def test_default_status_is_pending(self) -> None:
        """Order 默认 status 为 PENDING。"""
        order = Order(
            id=1,
            timestamp=_TS,
            symbol=Symbol("600519"),
            side="buy",
            quantity=100,
            signal_reason="test",
        )
        assert order.status == OrderStatus.PENDING

    def test_default_filled_zero(self) -> None:
        """Order 默认 filled_quantity 和 filled_price 为 0。"""
        order = Order(
            id=1,
            timestamp=_TS,
            symbol=Symbol("600519"),
            side="buy",
            quantity=100,
            signal_reason="test",
        )
        assert order.filled_quantity == 0
        assert order.filled_price == 0.0


class TestOrderFrozen:
    def test_order_is_frozen(self) -> None:
        """Order 是不可变的。"""
        order = Order(
            id=1,
            timestamp=_TS,
            symbol=Symbol("600519"),
            side="buy",
            quantity=100,
            signal_reason="test",
        )
        modified = False
        try:
            order.status = OrderStatus.FILLED  # type: ignore[misc]
        except AttributeError:
            modified = True
        assert modified


class TestWithStatus:
    def test_with_status_returns_new_order(self) -> None:
        """with_status 返回新 Order，原 Order 不变。"""
        order = Order(
            id=1,
            timestamp=_TS,
            symbol=Symbol("600519"),
            side="buy",
            quantity=100,
            signal_reason="test",
        )
        filled = order.with_status(
            OrderStatus.FILLED,
            filled_quantity=100,
            filled_price=10.5,
        )
        assert filled.status == OrderStatus.FILLED
        assert filled.filled_quantity == 100
        assert filled.filled_price == 10.5
        # 原始不变
        assert order.status == OrderStatus.PENDING
        assert order.filled_quantity == 0

    def test_with_status_preserves_fields(self) -> None:
        """with_status 保留其他字段。"""
        order = Order(
            id=5,
            timestamp=_TS,
            symbol=Symbol("000858"),
            side="sell",
            quantity=200,
            signal_reason="金叉",
        )
        filled = order.with_status(OrderStatus.FILLED, 200, 55.3)
        assert filled.id == 5
        assert filled.symbol == Symbol("000858")
        assert filled.side == "sell"
        assert filled.quantity == 200

    def test_with_status_cancelled(self) -> None:
        """取消订单。"""
        order = Order(
            id=1,
            timestamp=_TS,
            symbol=Symbol("600519"),
            side="buy",
            quantity=100,
            signal_reason="test",
        )
        cancelled = order.with_status(OrderStatus.CANCELLED)
        assert cancelled.status == OrderStatus.CANCELLED
        assert cancelled.filled_quantity == 0

    def test_with_status_rejected(self) -> None:
        """拒绝订单。"""
        order = Order(
            id=1,
            timestamp=_TS,
            symbol=Symbol("600519"),
            side="buy",
            quantity=100,
            signal_reason="test",
        )
        rejected = order.with_status(OrderStatus.REJECTED)
        assert rejected.status == OrderStatus.REJECTED
