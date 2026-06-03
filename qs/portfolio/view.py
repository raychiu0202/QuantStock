"""T3.1.3: PortfolioView — Portfolio 的只读视图。

D5 决策：策略只能通过只读视图访问账户状态，无法调用任何修改方法。

依赖约束（architecture §5）：
    portfolio 可依赖 commons + market，不依赖其他业务模块。
"""

from __future__ import annotations

from qs.portfolio.portfolio import Portfolio

__all__ = ["PortfolioView"]


class PortfolioView:
    """Portfolio 的只读视图，供 Strategy 安全读取账户状态。

    持有 Portfolio 引用（不是副本），所有属性实时反映最新状态。
    Phase 1 单品种：position_quantity / position_avg_cost 取唯一 Position 的值。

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
