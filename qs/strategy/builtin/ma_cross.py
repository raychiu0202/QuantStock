"""T4.2.2: MACrossStrategy — 双均线交叉策略。

金叉（fast 上穿 slow）买入，死叉（fast 下穿 slow）卖出。

依赖约束（architecture §5）：
    strategy 可依赖 commons + market + portfolio（只读），不依赖其他业务模块。
"""

from __future__ import annotations

from qs.market.types import MarketData
from qs.strategy.base import Strategy
from qs.strategy.indicators.sma import SMA

__all__ = ["MACrossStrategy"]


class MACrossStrategy(Strategy):
    """双均线交叉策略。

    金叉（fast 上穿 slow）买入，死叉（fast 下穿 slow）卖出。

    使用方式::

        strat = MACrossStrategy(fast_period=5, slow_period=20)
        strat.on_start()
        for bar in data_feed:
            strat.on_bar(bar)
            for signal in strat.drain_signals():
                ...
    """

    def __init__(self, fast_period: int = 5, slow_period: int = 20) -> None:
        super().__init__()
        if fast_period >= slow_period:
            raise ValueError(f"fast_period ({fast_period}) 必须 < slow_period ({slow_period})")
        self._fast_period = fast_period
        self._slow_period = slow_period
        self._fast_sma: SMA | None = None
        self._slow_sma: SMA | None = None
        self._prev_fast: float | None = None
        self._prev_slow: float | None = None

    def on_start(self) -> None:
        self._fast_sma = SMA(self._fast_period)
        self._slow_sma = SMA(self._slow_period)

    def on_bar(self, bar: MarketData) -> None:
        close = bar.close
        assert self._fast_sma is not None and self._slow_sma is not None
        self._fast_sma.update(close)
        self._slow_sma.update(close)

        if not self._fast_sma.is_ready or not self._slow_sma.is_ready:
            return

        curr_fast = self._fast_sma.value
        curr_slow = self._slow_sma.value

        if curr_fast is None or curr_slow is None:
            return

        if self._prev_fast is not None and self._prev_slow is not None:
            # 金叉：fast 上穿 slow
            if self._prev_fast <= self._prev_slow and curr_fast > curr_slow:
                self.buy(
                    f"金叉: fast={curr_fast:.2f} > slow={curr_slow:.2f}",
                )
            # 死叉：fast 下穿 slow
            elif self._prev_fast >= self._prev_slow and curr_fast < curr_slow:
                self.sell(
                    f"死叉: fast={curr_fast:.2f} < slow={curr_slow:.2f}",
                )

        self._prev_fast = curr_fast
        self._prev_slow = curr_slow
