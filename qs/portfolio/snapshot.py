"""T3.1.2: EquitySnapshot — 权益快照值对象。

某时刻的账户状态冻结：现金、持仓市值、总权益、浮动盈亏。

依赖约束（architecture §5）：
    portfolio 可依赖 commons + market，不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

__all__ = ["EquitySnapshot"]


@dataclass(frozen=True)
class EquitySnapshot:
    """某时刻的权益快照。

    Attributes:
        timestamp: 快照时间。
        cash: 当前现金。
        position_value: 持仓市值。
        total_equity: 总权益（cash + position_value）。
        unrealized_pnl: 未实现盈亏。
        realized_pnl: 累计已实现盈亏。
    """

    timestamp: datetime
    cash: float
    position_value: float
    total_equity: float
    unrealized_pnl: float
    realized_pnl: float
