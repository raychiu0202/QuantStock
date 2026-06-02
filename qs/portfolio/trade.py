"""T3.1.1: Trade — 成交回报值对象。

Trade 是 Broker 撮合后产出的不可变记录，由 Portfolio 消费。

依赖约束（architecture §5）：
    portfolio 可依赖 commons + market，不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from qs.commons.types import Symbol

__all__ = ["Trade"]


@dataclass(frozen=True)
class Trade:
    """成交回报（值对象，不可变）。

    Attributes:
        order_id: 关联的订单 ID。
        timestamp: 成交时间（tz-aware）。
        symbol: 标的代码。
        side: 买卖方向（"buy" / "sell"）。
        price: 成交价格（含滑点）。
        quantity: 成交数量（股）。
        commission: 佣金。
        stamp_duty: 印花税（仅卖出）。
    """

    order_id: int
    timestamp: datetime
    symbol: Symbol
    side: str
    price: float
    quantity: int
    commission: float
    stamp_duty: float
