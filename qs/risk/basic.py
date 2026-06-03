"""T3.3.1: BasicRiskManager — 5 条基础风控规则。

规则：
1. 仓位上限：单笔投入不超过 max_position_pct
2. 手数校验：数量必须是 100 整数倍，不足 100 拒绝
3. 卖出校验：卖出不超过当前持仓
4. 单日止损：当日亏损超限则拒绝
5. 最大回撤：触发 should_stop

依赖约束（architecture §5）：
    risk 可依赖 commons + market + portfolio，不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass

from qs.broker.order import Order
from qs.commons.signal import Signal
from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio
from qs.risk.base import RiskManager

__all__ = ["BasicRiskManager", "RiskRules"]

_HUNDRED = 100


@dataclass(frozen=True)
class RiskRules:
    """风控规则配置。"""

    max_position_pct: float = 1.0
    daily_loss_limit: float = 0.05
    max_drawdown: float = 0.20


class BasicRiskManager(RiskManager):
    """基础风控管理器（5 条规则）。"""

    def __init__(self, rules: RiskRules, next_order_id: int = 1) -> None:
        self._rules = rules
        self._next_order_id = next_order_id

    def check(self, signal: Signal, portfolio: Portfolio, price: float) -> Order | None:
        """依次检查 5 条规则。"""
        quantity = signal.quantity
        is_sell = quantity < 0

        if is_sell:
            return self._check_sell(signal, portfolio, abs(quantity), price)
        return self._check_buy(signal, portfolio, quantity, price)

    def _check_buy(
        self, signal: Signal, portfolio: Portfolio, quantity: int, price: float
    ) -> Order | None:
        # R4: 单日止损
        if self._daily_loss_exceeded(portfolio):
            return None

        # R1: 仓位上限
        max_invest = portfolio.current_equity * self._rules.max_position_pct
        existing = self._get_position_value(portfolio, signal.symbol)
        available = max_invest - existing
        max_qty_by_value = int(available / price) if price > 0 else 0
        quantity = min(quantity, max_qty_by_value)

        # R2: 手数校验
        quantity = (quantity // _HUNDRED) * _HUNDRED
        if quantity < _HUNDRED:
            return None

        return self._create_order(signal, "buy", quantity)

    def _check_sell(
        self, signal: Signal, portfolio: Portfolio, quantity: int, price: float
    ) -> Order | None:
        # R3: 卖出校验
        pos = portfolio.get_position(signal.symbol)
        if quantity > pos.quantity:
            return None

        # R2: 手数校验
        quantity = (quantity // _HUNDRED) * _HUNDRED
        if quantity < _HUNDRED:
            return None

        return self._create_order(signal, "sell", quantity)

    def should_stop(self, portfolio: Portfolio) -> bool:
        """R5: 最大回撤止损。"""
        return portfolio.drawdown >= self._rules.max_drawdown

    def _daily_loss_exceeded(self, portfolio: Portfolio) -> bool:
        """检查单日亏损是否超限。"""
        pnl_pct = portfolio.total_pnl / portfolio.initial_cash
        return pnl_pct <= -self._rules.daily_loss_limit

    def _get_position_value(self, portfolio: Portfolio, symbol: Symbol) -> float:
        """获取某标的的持仓市值。"""
        pos = portfolio.get_position(symbol)
        return pos.market_value

    def _create_order(self, signal: Signal, side: str, quantity: int) -> Order:
        """创建 Order。"""
        order = Order(
            id=self._next_order_id,
            timestamp=signal.timestamp,
            symbol=signal.symbol,
            side=side,
            quantity=quantity,
            signal_reason=signal.reason,
        )
        self._next_order_id += 1
        return order
