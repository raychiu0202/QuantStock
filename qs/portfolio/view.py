"""T3.1.3: PortfolioView — Portfolio 的只读视图。

D5 决策：策略只能通过只读视图访问账户状态，无法调用任何修改方法。

依赖约束（architecture §5）：
    portfolio 可依赖 commons + market，不依赖其他业务模块。
"""

from __future__ import annotations

from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.position import Position

__all__ = ["PortfolioView"]


class PortfolioView:
    """Portfolio 的只读视图，供 Strategy 安全读取账户状态。

    持有 Portfolio 引用（不是副本），所有属性实时反映最新状态。

    使用方式::

        view = PortfolioView(portfolio)
        print(view.cash, view.total_equity, view.position_quantity)
    """

    def __init__(self, portfolio: Portfolio) -> None:
        self._portfolio = portfolio

    @property
    def cash(self) -> float:
        """当前可用现金。"""
        return self._portfolio.cash

    @property
    def position_quantity(self) -> int:
        """持仓数量（Phase 1 单品种）。空仓返回 0。"""
        for pos in self._portfolio.positions.values():
            return pos.quantity
        return 0

    @property
    def position_avg_cost(self) -> float:
        """持仓平均成本（Phase 1 单品种）。空仓返回 0.0。"""
        for pos in self._portfolio.positions.values():
            return pos.average_cost
        return 0.0

    @property
    def market_value(self) -> float:
        """持仓市值。"""
        return sum(p.market_value for p in self._portfolio.positions.values())

    @property
    def total_equity(self) -> float:
        """当前总权益 = cash + 持仓市值。"""
        return self._portfolio.current_equity

    @property
    def drawdown(self) -> float:
        """当前回撤比例（0~1）。"""
        return self._portfolio.drawdown

    # ── 多品种查询方法 ──

    def get_position(self, symbol: Symbol) -> Position:
        """获取指定品种的持仓（无持仓返回空 Position）。"""
        return self._portfolio.get_position(symbol)

    @property
    def position_symbols(self) -> list[Symbol]:
        """当前持有仓位的品种列表。"""
        return [sym for sym, pos in self._portfolio.positions.items() if pos.quantity > 0]

    @property
    def total_exposure(self) -> float:
        """总仓位占比（持仓市值 / 总权益）。"""
        equity = self.total_equity
        if equity <= 0:
            return 0.0
        return self.market_value / equity
