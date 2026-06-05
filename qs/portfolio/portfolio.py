"""T3.1.2: Portfolio — 账户聚合根。

Portfolio 管理现金、持仓（dict[Symbol, Position]）、权益曲线、交易记录。
Phase 1 单品种，positions 最多一个条目。

依赖约束（architecture §5）：
    portfolio 可依赖 commons + market，不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from qs.commons.types import Symbol
from qs.portfolio.position import Position
from qs.portfolio.snapshot import EquitySnapshot
from qs.portfolio.trade import Trade

__all__ = ["Portfolio"]


@dataclass
class Portfolio:
    """账户聚合根（现金 + 多个 Position）。

    使用方式::

        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(buy_trade)
        pf.update_market_price(symbol, price)
        snap = pf.snapshot(timestamp)
    """

    initial_cash: float
    cash: float
    positions: dict[Symbol, Position] = field(default_factory=dict)
    equity_curve: list[EquitySnapshot] = field(default_factory=list)
    trades: list[Trade] = field(default_factory=list)
    _peak_equity: float = 0.0
    _prev_day_equity: float = 0.0

    @classmethod
    def create(cls, initial_cash: float) -> Portfolio:
        """创建初始 Portfolio。

        Args:
            initial_cash: 初始资金（必须为正数）。

        Returns:
            初始化后的 Portfolio。

        Raises:
            ValueError: initial_cash 非正数。
        """
        if initial_cash <= 0:
            raise ValueError(f"初始资金必须为正数，实际：{initial_cash}")
        pf = cls(initial_cash=initial_cash, cash=initial_cash)
        pf._peak_equity = initial_cash
        pf._prev_day_equity = initial_cash
        return pf

    @property
    def current_equity(self) -> float:
        """当前总权益 = cash + 所有持仓市值。"""
        position_value = sum(p.market_value for p in self.positions.values())
        return self.cash + position_value

    @property
    def total_pnl(self) -> float:
        """从初始到现在的总盈亏。"""
        return self.current_equity - self.initial_cash

    @property
    def drawdown(self) -> float:
        """当前回撤比例（0~1）。"""
        if self._peak_equity <= 0:
            return 0.0
        return (self._peak_equity - self.current_equity) / self._peak_equity

    @property
    def daily_pnl_pct(self) -> float:
        """当日盈亏比例（相对于前一日收盘权益）。"""
        if self._prev_day_equity <= 0:
            return 0.0
        return (self.current_equity - self._prev_day_equity) / self._prev_day_equity

    def apply_trade(self, trade: Trade) -> None:
        """应用成交回报：扣/加现金，更新 Position。

        Args:
            trade: 成交回报。
        """
        if trade.side == "buy":
            cost = trade.price * trade.quantity + trade.commission
            self.cash -= cost
        elif trade.side == "sell":
            proceeds = trade.price * trade.quantity - trade.commission - trade.stamp_duty
            self.cash += proceeds

        # 获取或创建 Position
        if trade.symbol not in self.positions:
            self.positions[trade.symbol] = Position(symbol=trade.symbol)

        self.positions[trade.symbol].apply_trade(trade)
        self.trades.append(trade)

    def update_market_price(self, symbol: Symbol, price: float) -> None:
        """更新某标的的最新市价。

        Args:
            symbol: 标的代码。
            price: 最新价格。
        """
        if symbol in self.positions:
            self.positions[symbol].update_market_price(price)

    def snapshot(self, timestamp: datetime) -> EquitySnapshot:
        """拍摄当前权益快照并追加到 equity_curve。

        Args:
            timestamp: 快照时间。

        Returns:
            EquitySnapshot。
        """
        position_value = sum(p.market_value for p in self.positions.values())
        unrealized = sum(p.unrealized_pnl for p in self.positions.values())
        realized = sum(p.realized_pnl for p in self.positions.values())
        equity = self.cash + position_value

        # 更新峰值
        if equity > self._peak_equity:
            self._peak_equity = equity

        # 记录前一日权益（供日度风控使用）
        self._prev_day_equity = equity

        snap = EquitySnapshot(
            timestamp=timestamp,
            cash=self.cash,
            position_value=position_value,
            total_equity=equity,
            unrealized_pnl=unrealized,
            realized_pnl=realized,
        )
        self.equity_curve.append(snap)
        return snap

    def get_position(self, symbol: Symbol) -> Position:
        """获取持仓（不存在则返回空 Position）。"""
        if symbol in self.positions:
            return self.positions[symbol]
        return Position(symbol=symbol)
