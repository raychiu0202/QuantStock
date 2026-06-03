"""CombinedStrategy — 双策略竞争组合。

两个策略同时运行，每根 bar 各自产生信号：
- 同方向买入：取仓位更大的信号（更激进的）
- 同方向卖出：取任一信号（都触发了就走）
- 只有一个策略产生信号：直接采用
- 无信号：不操作

持仓状态在两个策略间共享，防止重复开仓。

依赖约束（architecture §5）：
    strategy 可依赖 commons + market + portfolio（只读），不依赖其他业务模块。
"""

from __future__ import annotations

from qs.commons.signal import Signal
from qs.market.types import MarketData
from qs.strategy.base import Strategy
from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy
from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

__all__ = ["CombinedStrategy"]


class CombinedStrategy(Strategy):
    """双策略竞争组合。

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
        tb_breakout_period: int = 15,
        tb_stop_period: int = 10,
        tb_volume_ratio: float = 1.5,
        tb_trailing_pct: float = 0.05,
        br_rsi_oversold: float = 30.0,
        br_trailing_pct: float = 0.05,
    ) -> None:
        super().__init__()

        # 子策略
        self._tb = TrendBreakoutStrategy(
            breakout_period=tb_breakout_period,
            stop_period=tb_stop_period,
            volume_ratio_threshold=tb_volume_ratio,
            trailing_stop_pct=tb_trailing_pct,
        )
        self._br = BollingerRevertStrategy(
            rsi_oversold=br_rsi_oversold,
            trailing_stop_pct=br_trailing_pct,
        )

    def on_start(self) -> None:
        self._tb.on_start()
        self._br.on_start()

    def on_bar(self, bar: MarketData) -> None:
        # 同步 portfolio_view + current_bar 给子策略
        self._tb._portfolio_view = self._portfolio_view
        self._br._portfolio_view = self._portfolio_view
        self._tb._current_bar = bar
        self._br._current_bar = bar

        # 两个策略同时运行
        self._tb.on_bar(bar)
        self._br.on_bar(bar)

        # 收集各自信号
        tb_signals = self._tb.drain_signals()
        br_signals = self._br.drain_signals()

        # 合并信号
        chosen = self._merge_signals(tb_signals, br_signals)

        # 转发选中的信号
        for s in chosen:
            self._signals.append(s)

        # 同步持仓状态：如果任一策略开仓，通知另一个
        if self._tb._in_position or self._br._in_position:
            in_pos = self._tb._in_position or self._br._in_position
            entry = self._tb._entry_price or self._br._entry_price
            highest = self._tb._highest_since_entry or self._br._highest_since_entry
            self._tb._in_position = in_pos
            self._br._in_position = in_pos
            if entry is not None:
                self._tb._entry_price = entry
                self._br._entry_price = entry
            if highest is not None:
                self._tb._highest_since_entry = highest
                self._br._highest_since_entry = highest
        else:
            # 两者都没持仓 → 确保清零
            self._tb._entry_price = None
            self._tb._highest_since_entry = None
            self._br._entry_price = None
            self._br._highest_since_entry = None

    def _merge_signals(self, tb_signals: list[Signal], br_signals: list[Signal]) -> list[Signal]:
        """合并两个策略的信号。"""
        if not tb_signals and not br_signals:
            return []
        if not tb_signals:
            return br_signals
        if not br_signals:
            return tb_signals

        # 两个都有信号
        tb_s = tb_signals[0]
        br_s = br_signals[0]

        tb_buy = tb_s.quantity > 0
        br_buy = br_s.quantity > 0
        tb_sell = tb_s.quantity < 0
        br_sell = br_s.quantity < 0

        if tb_buy and br_buy:
            # 同方向买入：取仓位更大的
            return [tb_s if tb_s.quantity >= br_s.quantity else br_s]
        if tb_sell and br_sell:
            # 同方向卖出：取任一
            return [tb_s]
        # 反方向信号（一个买一个卖）→ 不操作
        return []
