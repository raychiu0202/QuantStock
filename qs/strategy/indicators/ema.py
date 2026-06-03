"""T4.1.2: EMA — 指数移动平均线。"""

from __future__ import annotations

from qs.strategy.indicators.base import Indicator

__all__ = ["EMA"]


class EMA(Indicator):
    """指数移动平均线。

    公式：EMA_t = α × value_t + (1-α) × EMA_{t-1}，其中 α = 2/(period+1)。
    第一根用 SMA 初始化（需 period 个数据点）。
    """

    def __init__(self, period: int) -> None:
        self._period = period
        self._alpha = 2.0 / (period + 1)
        self._count = 0
        self._sum = 0.0
        self._ema: float | None = None

    def update(self, value: float) -> None:
        self._count += 1
        if self._count <= self._period:
            self._sum += value
            if self._count == self._period:
                self._ema = self._sum / self._period
        else:
            self._ema = self._alpha * value + (1 - self._alpha) * self._ema  # type: ignore[operator]

    @property
    def value(self) -> float | None:
        return self._ema

    @property
    def is_ready(self) -> bool:
        return self._count >= self._period
