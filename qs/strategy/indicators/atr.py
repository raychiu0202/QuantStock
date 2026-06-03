"""ATR — 平均真实波幅（Average True Range）。

使用 Wilder 平滑法计算，用于衡量市场波动程度。
典型用途：仓位管理（ATR 越大仓位越小）和止损设定。

依赖约束（architecture §5）：
    strategy 可依赖 commons + market + portfolio（只读），不依赖其他业务模块。
"""

from __future__ import annotations

from qs.strategy.indicators.base import Indicator

__all__ = ["ATR"]


class ATR(Indicator):
    """平均真实波幅（Average True Range）。

    使用 Wilder 平滑法：
    - TR = max(H-L, |H-prevC|, |L-prevC|)
    - ATR = Wilder average of TR over period

    注意：需要用 ``update_bar(high, low, close)`` 而非 ``update(value)``
    来提供完整的价格信息。
    """

    def __init__(self, period: int = 14) -> None:
        self._period = period
        self._prev_close: float | None = None
        self._count = 0
        self._tr_sum = 0.0
        self._atr: float | None = None

    def update(self, value: float) -> None:
        """不支持单值更新，请使用 update_bar()。"""
        raise NotImplementedError("ATR 需要 update_bar(high, low, close)")

    def update_bar(self, high: float, low: float, close: float) -> None:
        """增量更新：传入当根 K 线的最高价、最低价、收盘价。"""
        self._count += 1

        # 计算 True Range
        tr = high - low
        if self._prev_close is not None:
            tr = max(tr, abs(high - self._prev_close), abs(low - self._prev_close))
        self._prev_close = close

        if self._count <= self._period:
            # 初始累积
            self._tr_sum += tr
            if self._count == self._period:
                self._atr = self._tr_sum / self._period
        else:
            # Wilder 平滑（此时 self._atr 一定已初始化）
            assert self._atr is not None
            self._atr = (self._atr * (self._period - 1) + tr) / self._period

    @property
    def value(self) -> float | None:
        return self._atr

    @property
    def is_ready(self) -> bool:
        return self._count > self._period
