"""BollingerBands — 布林带指标。

中轨 = SMA(close, period)
上轨 = 中轨 + k × stddev
下轨 = 中轨 - k × stddev

用于衡量价格的波动范围和相对位置。
"""

from __future__ import annotations

from collections import deque
from statistics import mean, stdev

from qs.strategy.indicators.base import Indicator

__all__ = ["BollingerBands"]


class BollingerBands(Indicator):
    """布林带指标。

    使用方式::

        bb = BollingerBands(period=20, num_std=2.0)
        for bar in data_feed:
            bb.update(bar.close)
            if bb.is_ready:
                print(bb.upper, bb.middle, bb.lower)
    """

    def __init__(self, period: int = 20, num_std: float = 2.0) -> None:
        self._period = period
        self._num_std = num_std
        self._window: deque[float] = deque(maxlen=period)
        self._middle: float | None = None
        self._upper: float | None = None
        self._lower: float | None = None

    def update(self, value: float) -> None:
        self._window.append(value)
        if self.is_ready:
            self._middle = mean(self._window)
            sd = stdev(self._window)
            self._upper = self._middle + self._num_std * sd
            self._lower = self._middle - self._num_std * sd

    @property
    def value(self) -> float | None:
        return self._middle

    @property
    def is_ready(self) -> bool:
        return len(self._window) >= self._period

    @property
    def middle(self) -> float | None:
        """中轨（SMA）。"""
        return self._middle

    @property
    def upper(self) -> float | None:
        """上轨。"""
        return self._upper

    @property
    def lower(self) -> float | None:
        """下轨。"""
        return self._lower

    @property
    def bandwidth(self) -> float | None:
        """带宽 = (上轨 - 下轨) / 中轨。"""
        if self._middle is None or self._middle == 0:
            return None
        if self._upper is None or self._lower is None:
            return None
        return (self._upper - self._lower) / self._middle
