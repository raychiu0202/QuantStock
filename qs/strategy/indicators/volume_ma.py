"""VolumeMA — 成交量移动平均线。

计算成交量的简单移动平均，用于判断当前成交量是否放大或缩小。
典型用途：放量突破确认（当日成交量 > 均量 × 阈值）。

依赖约束（architecture §5）：
    strategy 可依赖 commons + market + portfolio（只读），不依赖其他业务模块。
"""

from __future__ import annotations

from collections import deque
from statistics import mean

from qs.strategy.indicators.base import Indicator

__all__ = ["VolumeMA"]


class VolumeMA(Indicator):
    """成交量简单移动平均线。

    与 SMA 实现一致，语义上用于成交量分析。
    """

    def __init__(self, period: int = 20) -> None:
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
