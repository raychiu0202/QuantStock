"""T3.2.3: Order — 订单值对象。

Order 是经过风控检查后的正式订单，送给 Broker 执行。
Phase 3：新增 OrderStatus 枚举，Order 增加 status/filled 字段。

依赖约束（architecture §5）：
    broker 可依赖 commons + market + portfolio，不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from qs.commons.types import Symbol

__all__ = ["Order", "OrderStatus"]


class OrderStatus(Enum):
    """订单状态。"""

    PENDING = "pending"
    FILLED = "filled"
    PARTIALLY_FILLED = "partially_filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


@dataclass(frozen=True)
class Order:
    """订单（值对象，不可变）。

    Attributes:
        id: 全局唯一订单 ID。
        timestamp: 创建时间。
        symbol: 标的代码。
        side: 买卖方向（"buy" / "sell"）。
        quantity: 订单数量（必须是 100 的整数倍）。
        signal_reason: 关联的信号原因。
        status: 订单状态（默认 PENDING）。
        filled_quantity: 已成交数量。
        filled_price: 成交均价。
    """

    id: int
    timestamp: datetime
    symbol: Symbol
    side: str
    quantity: int
    signal_reason: str
    status: OrderStatus = OrderStatus.PENDING
    filled_quantity: int = 0
    filled_price: float = 0.0

    def with_status(
        self,
        status: OrderStatus,
        filled_quantity: int = 0,
        filled_price: float = 0.0,
    ) -> Order:
        """返回更新状态后的新 Order（保持不可变）。"""
        return Order(
            id=self.id,
            timestamp=self.timestamp,
            symbol=self.symbol,
            side=self.side,
            quantity=self.quantity,
            signal_reason=self.signal_reason,
            status=status,
            filled_quantity=filled_quantity,
            filled_price=filled_price,
        )
