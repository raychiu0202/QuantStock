"""T4.1.1: SMA — 简单移动平均线。"""

from __future__ import annotations

from collections import deque
from statistics import mean

from qs.strategy.indicators.base import Indicator

__all__ = ["SMA"]


class SMA(Indicator):
    """简单移动平均线。

    维护一个固定长度的滑动窗口，每次 update 推入新值，
    窗口满后 is_ready=True，value = mean(窗口内所有值)。
    """

    def __init__(self, period: int) -> None:
        self._period = period
        self._window: deque[float] = deque(maxlen=period)

    def update(self, value: float) -> None:
        self._window.append(value)

    @property
    def value(self) -> float | None:
        if not self.is_ready:
            return None
        return mean(self._window)

    @property
    def is_ready(self) -> bool:
        return len(self._window) >= self._period
