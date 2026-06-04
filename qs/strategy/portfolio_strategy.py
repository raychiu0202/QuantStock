"""PortfolioStrategy — 多品种组合策略路由器。

按 bar.symbol 将行情路由到对应子策略，收集合并信号。
每个子策略独立维护指标状态，共享同一个 Portfolio。

使用方式::

    from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

    strat = PortfolioStrategy(
        {
            Symbol("600519"): TrendBreakoutStrategy,
            Symbol("000858"): TrendBreakoutStrategy,
        }
    )
    strat.on_start()
    for bar in multi_feed:
        strat.on_bar(bar)
        signals = strat.drain_signals()
"""

from __future__ import annotations

from collections.abc import Callable

from qs.commons.types import Symbol
from qs.market.types import MarketData
from qs.strategy.base import Strategy

__all__ = ["PortfolioStrategy"]


class PortfolioStrategy(Strategy):
    """多品种组合策略路由器。

    每个 symbol 对应一个独立的子策略实例。
    on_bar 收到 bar 后按 symbol 路由到对应子策略。
    """

    def __init__(
        self,
        strategy_factories: dict[Symbol, Callable[[], Strategy]],
    ) -> None:
        super().__init__()
        self._factories = strategy_factories
        self._sub_strategies: dict[Symbol, Strategy] = {}

    def on_start(self) -> None:
        """初始化所有子策略。"""
        for sym, factory in self._factories.items():
            strat = factory()
            self._sub_strategies[sym] = strat
            strat.on_start()

    def on_bar(self, bar: MarketData) -> None:
        """将 bar 路由到对应子策略。"""
        sym = bar.symbol
        strat = self._sub_strategies.get(sym)
        if strat is None:
            return

        # 注入当前 bar 和 portfolio view 到子策略
        strat._current_bar = bar
        strat._portfolio_view = self._portfolio_view
        strat.on_bar(bar)

        # 收集子策略产生的信号
        for sig in strat.drain_signals():
            self._signals.append(sig)

    def on_finish(self) -> None:
        """结束所有子策略。"""
        for strat in self._sub_strategies.values():
            strat.on_finish()
