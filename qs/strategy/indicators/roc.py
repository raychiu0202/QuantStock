"""ROC — 变化率（Rate of Change）指标。

ROC = (当前价 - N周期前价) / N周期前价 * 100

衡量价格动量，正值上涨，负值下跌。
"""

from __future__ import annotations

from collections import deque

from qs.strategy.indicators.base import Indicator

__all__ = ["ROC"]


class ROC(Indicator):
    """变化率指标。

    使用方式::

        roc = ROC(period=12)
        for bar in data_feed:
            roc.update(bar.close)
            if roc.is_ready:
                print(roc.value)  # 百分比，如 5.3 表示涨了 5.3%
    """

    def __init__(self, period: int = 12) -> None:
        self._period = period
        self._window: deque[float] = deque(maxlen=period + 1)

    def update(self, value: float) -> None:
        self._window.append(value)

    @property
    def value(self) -> float | None:
        if not self.is_ready:
            return None
        old = self._window[0]
        if old == 0:
            return None
        return (self._window[-1] - old) / old * 100

    @property
    def is_ready(self) -> bool:
        return len(self._window) > self._period
