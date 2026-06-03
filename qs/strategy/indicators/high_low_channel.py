"""HighLowChannel — 唐奇安通道（滚动最高价/最低价）。

在滚动 N 周期窗口中跟踪最高价和最低价。
典型用途：趋势突破（价格突破 N 日最高价买入）和止损（跌破 N 日最低价卖出）。

依赖约束（architecture §5）：
    strategy 可依赖 commons + market + portfolio（只读），不依赖其他业务模块。
"""

from __future__ import annotations

from collections import deque

from qs.strategy.indicators.base import Indicator

__all__ = ["HighLowChannel"]


class HighLowChannel(Indicator):
    """唐奇安通道：滚动窗口内的最高价和最低价。

    注意：需要用 ``update_bar(high, low)`` 而非 ``update(value)``
    来提供完整的价格信息。
    """

    def __init__(self, period: int = 20) -> None:
        self._period = period
        self._highs: deque[float] = deque(maxlen=period)
        self._lows: deque[float] = deque(maxlen=period)

    def update(self, value: float) -> None:
        """不支持单值更新，请使用 update_bar()。"""
        raise NotImplementedError("HighLowChannel 需要 update_bar(high, low)")

    def update_bar(self, high: float, low: float) -> None:
        """增量更新：传入当根 K 线的最高价和最低价。"""
        self._highs.append(high)
        self._lows.append(low)

    @property
    def highest(self) -> float | None:
        """窗口内的最高价。"""
        if not self.is_ready:
            return None
        return max(self._highs)

    @property
    def lowest(self) -> float | None:
        """窗口内的最低价。"""
        if not self.is_ready:
            return None
        return min(self._lows)

    @property
    def value(self) -> float | None:
        """主值返回 highest（与唐奇安通道上轨一致）。"""
        return self.highest

    @property
    def is_ready(self) -> bool:
        return len(self._highs) >= self._period
