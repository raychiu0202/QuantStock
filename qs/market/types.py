"""T2.1.1: 行情数据类型 —— MarketData（不可变 K 线）+ Timeframe（日/周线枚举）。

MarketData 是整个系统最核心的值对象——一根 K 线。
所有策略、回测、报告都围绕它运转。

设计原则：
    - frozen dataclass：不可变，避免意外修改（PRIN-003 单一职责）
    - 构造时校验：timestamp 必须带时区、high >= low、volume >= 0
    - Domain Core 用 dataclasses 而非 pydantic（architecture §8.3）

依赖约束（architecture §5）：
    本模块仅依赖 qs.commons（Symbol），不依赖其他业务模块。

参考：qs/specs/T2.1.1-spec.md / domain_model §4.1 / architecture §3.1
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from qs.commons.types import Symbol

__all__ = ["MarketData", "Timeframe"]


class Timeframe(Enum):
    """K 线周期。

    Phase 1 仅支持日线和周线（DEC-002）。
    """

    DAY = "day"
    WEEK = "week"


@dataclass(frozen=True)
class MarketData:
    """不可变 K 线对象（OHLCV）。

    一根 K 线描述"某个标的在某段时间内"的开/高/低/收/量。

    Attributes:
        symbol:          标的代码（如 ``"510300"`）。
        timestamp:       K 线结束时刻，必须 timezone-aware（RULE-009）。
        timeframe:       日线或周线。
        open:            开盘价。
        high:            最高价。
        low:             最低价。
        close:           收盘价。
        volume:          成交量（非负）。
        amount:          成交额（可选，akshare 提供）。
        adjusted_close:  复权收盘价（可选，DEC-020 前复权）。
    """

    symbol: Symbol
    timestamp: datetime
    timeframe: Timeframe
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: float | None = None
    adjusted_close: float | None = None

    def __post_init__(self) -> None:
        if self.timestamp.tzinfo is None:
            raise TypeError(
                "MarketData.timestamp 必须是 timezone-aware datetime，"
                "收到 naive datetime——请显式附加 tzinfo（RULE-009）。"
            )
        if self.high < self.low:
            raise ValueError(f"MarketData.high({self.high}) 不能小于 low({self.low})。")
        if self.volume < 0:
            raise ValueError(f"MarketData.volume 不能为负，收到 {self.volume}。")
