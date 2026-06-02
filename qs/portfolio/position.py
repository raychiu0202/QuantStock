"""T3.1.1: Position — 单标的持仓状态。

Position 管理一个标的的持仓数量、平均成本、已实现盈亏。
通过 apply_trade(trade) 更新持仓，update_market_price(price) 更新市值。

业务规则：
    R1: 买入/卖出数量必须是 100 的整数倍（A 股 1 手 = 100 股）
    R6: 不允许做空（quantity >= 0）

依赖约束（architecture §5）：
    portfolio 可依赖 commons + market，不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass

from qs.commons.types import Symbol
from qs.portfolio.trade import Trade

__all__ = ["Position"]

_HUNDRED = 100


@dataclass
class Position:
    """单标的持仓状态。

    使用方式::

        pos = Position(symbol=Symbol("510300"))
        pos.apply_trade(buy_trade)
        pos.update_market_price(current_price)
        print(pos.market_value, pos.unrealized_pnl)
    """

    symbol: Symbol
    quantity: int = 0
    average_cost: float = 0.0
    realized_pnl: float = 0.0
    last_price: float = 0.0

    @property
    def market_value(self) -> float:
        """市值 = quantity × last_price。"""
        return self.quantity * self.last_price

    @property
    def unrealized_pnl(self) -> float:
        """未实现盈亏 = (last_price - average_cost) × quantity。"""
        return (self.last_price - self.average_cost) * self.quantity

    def is_empty(self) -> bool:
        """是否空仓。"""
        return self.quantity == 0

    def apply_trade(self, trade: Trade) -> None:
        """根据成交回报更新持仓。

        Args:
            trade: 成交回报。

        Raises:
            ValueError: 数量非 100 整数倍（R1）或做空（R6）。
        """
        if trade.quantity % _HUNDRED != 0:
            raise ValueError(f"A 股交易数量必须是 100 的整数倍，实际：{trade.quantity}")

        if trade.side == "buy":
            self._apply_buy(trade)
        elif trade.side == "sell":
            self._apply_sell(trade)
        else:
            raise ValueError(f"未知交易方向：{trade.side}")

    def _apply_buy(self, trade: Trade) -> None:
        """买入：更新平均成本。"""
        trade_amount = trade.price * trade.quantity
        old_market_value = self.quantity * self.average_cost

        new_quantity = self.quantity + trade.quantity
        new_cost = (old_market_value + trade_amount + trade.commission) / new_quantity

        self.quantity = new_quantity
        self.average_cost = new_cost

    def _apply_sell(self, trade: Trade) -> None:
        """卖出：更新已实现盈亏，检查做空。"""
        if trade.quantity > self.quantity:
            raise ValueError(f"卖出数量（{trade.quantity}）超过持仓（{self.quantity}），不允许做空")

        # 已实现盈亏 = (卖出价 - 平均成本) × 数量 - 费用
        pnl = (trade.price - self.average_cost) * trade.quantity
        pnl -= trade.commission
        pnl -= trade.stamp_duty
        self.realized_pnl += pnl

        self.quantity -= trade.quantity

        # 清仓时重置平均成本
        if self.quantity == 0:
            self.average_cost = 0.0

    def update_market_price(self, price: float) -> None:
        """更新最新市价。

        Args:
            price: 当前市价。
        """
        self.last_price = price
