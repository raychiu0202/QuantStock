"""T4.1.3: RSI — 相对强弱指标。"""

from __future__ import annotations

from qs.strategy.indicators.base import Indicator

__all__ = ["RSI"]


class RSI(Indicator):
    """相对强弱指标（Relative Strength Index）。

    使用 Wilder 平滑法：
    - avg_gain = (prev_avg_gain * (period-1) + current_gain) / period
    - avg_loss = (prev_avg_loss * (period-1) + current_loss) / period
    - RS = avg_gain / avg_loss
    - RSI = 100 - 100/(1+RS)

    范围 [0, 100]。
    """

    def __init__(self, period: int = 14) -> None:
        self._period = period
        self._prev_value: float | None = None
        self._count = 0
        self._avg_gain = 0.0
        self._avg_loss = 0.0
        self._rsi: float | None = None

    def update(self, value: float) -> None:
        self._count += 1

        if self._prev_value is None:
            self._prev_value = value
            return

        change = value - self._prev_value
        self._prev_value = value

        gain = max(change, 0.0)
        loss = max(-change, 0.0)

        if self._count <= self._period:
            # 初始累积
            self._avg_gain += gain
            self._avg_loss += loss
            if self._count == self._period:
                self._avg_gain /= self._period
                self._avg_loss /= self._period
                self._compute_rsi()
        else:
            # Wilder 平滑
            self._avg_gain = (self._avg_gain * (self._period - 1) + gain) / self._period
            self._avg_loss = (self._avg_loss * (self._period - 1) + loss) / self._period
            self._compute_rsi()

    def _compute_rsi(self) -> None:
        if self._avg_loss == 0:
            self._rsi = 100.0
        else:
            rs = self._avg_gain / self._avg_loss
            self._rsi = 100.0 - 100.0 / (1 + rs)

    @property
    def value(self) -> float | None:
        return self._rsi

    @property
    def is_ready(self) -> bool:
        return self._count > self._period
