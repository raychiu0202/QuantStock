"""CombinedStrategy — 双策略自适应组合。

根据布林带带宽自动判断市场状态：
- 带宽 > 阈值（趋势市）→ 趋势突破策略
- 带宽 ≤ 阈值（震荡市）→ 均值回归策略

两者共享持仓状态，同一时间只用一种策略的信号。

依赖约束（architecture §5）：
    strategy 可依赖 commons + market + portfolio（只读），不依赖其他业务模块。
"""

from __future__ import annotations

from qs.market.types import MarketData
from qs.strategy.base import Strategy
from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy
from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy
from qs.strategy.indicators.bollinger_bands import BollingerBands

__all__ = ["CombinedStrategy"]


class CombinedStrategy(Strategy):
    """双策略自适应组合。

    使用方式::

        strat = CombinedStrategy()
        strat.on_start()
        for bar in data_feed:
            strat.on_bar(bar)
            for signal in strat.drain_signals():
                ...
    """

    def __init__(
        self,
        bb_period: int = 20,
        bb_num_std: float = 2.0,
        bandwidth_threshold: float = 0.05,
        tb_breakout_period: int = 15,
        tb_stop_period: int = 10,
        tb_volume_ratio: float = 1.5,
        tb_trailing_pct: float = 0.05,
        br_rsi_oversold: float = 30.0,
        br_trailing_pct: float = 0.05,
    ) -> None:
        super().__init__()
        self._bandwidth_threshold = bandwidth_threshold

        # 子策略（延迟初始化 on_start）
        self._tb = TrendBreakoutStrategy(
            breakout_period=tb_breakout_period,
            stop_period=tb_stop_period,
            volume_ratio_threshold=tb_volume_ratio,
            trailing_stop_pct=tb_trailing_pct,
        )
        self._br = BollingerRevertStrategy(
            bb_period=bb_period,
            bb_num_std=bb_num_std,
            rsi_oversold=br_rsi_oversold,
            trailing_stop_pct=br_trailing_pct,
        )
        self._bb: BollingerBands | None = None
        self._active: str = "none"

    def on_start(self) -> None:
        self._tb.on_start()
        self._br.on_start()
        self._bb = BollingerBands(period=20, num_std=2.0)

    def on_bar(self, bar: MarketData) -> None:
        assert self._bb is not None

        # 更新市场状态指标
        self._bb.update(bar.close)

        # 判断市场状态
        if self._bb.is_ready and self._bb.bandwidth is not None:
            if self._bb.bandwidth > self._bandwidth_threshold:
                self._active = "trend"
            else:
                self._active = "revert"

        # 同步 portfolio_view 给子策略
        self._tb._portfolio_view = self._portfolio_view
        self._br._portfolio_view = self._portfolio_view

        # 同步 current_bar 给子策略
        self._tb._current_bar = bar
        self._br._current_bar = bar

        # 同步持仓状态给活跃策略
        if self._active == "trend":
            self._tb.on_bar(bar)
            # 同步 TB 持仓状态到 BR（防止 BR 以为没持仓而重复买入）
            self._br._in_position = self._tb._in_position
            self._br._entry_price = self._tb._entry_price
            self._br._highest_since_entry = self._tb._highest_since_entry
        elif self._active == "revert":
            self._br.on_bar(bar)
            # 同步 BR 持仓状态到 TB
            self._tb._in_position = self._br._in_position
            self._tb._entry_price = self._br._entry_price
            self._tb._highest_since_entry = self._br._highest_since_entry
            # 同步 TB 指标（让它持续更新）
        else:
            # 未就绪：更新两个策略的指标但不用信号
            self._tb.on_bar(bar)
            self._br.on_bar(bar)
            self._tb.drain_signals()
            self._br.drain_signals()
            return

        # 从活跃策略取信号，清空另一个
        if self._active == "trend":
            signals = self._tb.drain_signals()
            self._br.drain_signals()
        else:
            signals = self._br.drain_signals()
            self._tb.drain_signals()

        # 转发信号到主策略
        for s in signals:
            self._signals.append(s)
