"""T3.2.3: Order — 订单值对象。

Order 是经过风控检查后的正式订单，送给 Broker 执行。

依赖约束（architecture §5）：
    broker 可依赖 commons + market + portfolio，不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from qs.commons.types import Symbol

__all__ = ["Order"]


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
    """

    id: int
    timestamp: datetime
    symbol: Symbol
    side: str
    quantity: int
    signal_reason: str
