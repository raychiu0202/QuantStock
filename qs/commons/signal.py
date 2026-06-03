"""Signal — 策略交易信号值对象。

Signal 是策略"动了念头"的表达——想买/卖什么、多少量、为什么。
经过 RiskManager 检查后才变成 Order。

定义在 commons 中，供 strategy 和 risk 共同引用。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from qs.commons.types import Symbol

__all__ = ["Signal"]


@dataclass(frozen=True)
class Signal:
    """交易信号（值对象，不可变）。

    Attributes:
        timestamp: 信号时间。
        symbol: 标的代码。
        direction: 方向（"long"——Phase 1 只有做多）。
        quantity: 建议数量（股）。
        reason: 决策原因（必填，写入交易日志）。
    """

    timestamp: datetime
    symbol: Symbol
    direction: str
    quantity: int
    reason: str
