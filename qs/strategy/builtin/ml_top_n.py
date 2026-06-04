"""ML Top-N 股票轮动策略——按 ML 分数选 Top-N 股票。

每隔 N 个交易日再平衡：卖出不在 Top-N 的持仓，买入新进 Top-N。

依赖约束：strategy 可依赖 commons/market/factor/ml。
"""

from __future__ import annotations

from qs.market.types import MarketData
from qs.ml.cross_sectional_trainer import StockScore
from qs.strategy.base import Strategy

__all__ = ["MLTopNStrategy"]


class MLTopNStrategy(Strategy):
    """ML Top-N 股票轮动策略。

    再平衡逻辑：
    1. 每 ``rebalance_days`` 个交易日触发一次
    2. 调用外部提供的评分函数获取 Top-N
    3. 卖出不在 Top-N 的持仓
    4. 买入新进 Top-N

    Args:
        n_stocks: 持仓股票数量（默认 10）。
        rebalance_days: 再平衡间隔天数（默认 20）。
        scorer: 外部评分函数，返回 StockScore 列表。
    """

    def __init__(
        self,
        n_stocks: int = 10,
        rebalance_days: int = 20,
        scorer: object | None = None,
    ) -> None:
        super().__init__()
        self._n_stocks = n_stocks
        self._rebalance_days = rebalance_days
        self._scorer = scorer
        self._bar_count = 0
        self._current_top: set[str] = set()
        self._scores: list[StockScore] = []

    @property
    def n_stocks(self) -> int:
        return self._n_stocks

    @property
    def rebalance_days(self) -> int:
        return self._rebalance_days

    @property
    def current_top(self) -> set[str]:
        return self._current_top

    @property
    def scores(self) -> list[StockScore]:
        return self._scores

    def set_scores(self, scores: list[StockScore]) -> None:
        """外部注入评分结果（用于回测）。"""
        self._scores = scores
        self._current_top = {s.symbol for s in scores[: self._n_stocks]}

    def on_bar(self, bar: MarketData) -> None:
        """处理行情。"""
        self._bar_count += 1

        if self._bar_count % self._rebalance_days != 0:
            return

        if not self._scores:
            return

        # 获取当前持仓
        if self._portfolio_view is None:
            return

        held_symbols: set[str] = set()
        if hasattr(self._portfolio_view, "positions"):
            for sym in self._portfolio_view.positions:
                held_symbols.add(str(sym))

        # 卖出不在 Top-N 的
        for sym in held_symbols - self._current_top:
            self.sell(reason=f"Top-{self._n_stocks} 轮出: {sym}")

        # 买入新进 Top-N 的
        for sym in self._current_top - held_symbols:
            self.buy(reason=f"Top-{self._n_stocks} 轮入: {sym}")

    def on_start(self) -> None:
        """策略启动。"""
        self._bar_count = 0
