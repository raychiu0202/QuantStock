"""PerformanceAttribution — 逐品种业绩归因。

从 Portfolio 的 trades 和 positions 计算每个品种对组合的收益贡献和风险贡献。

收益贡献：
  - 已实现盈亏：卖出产生的盈利/亏损
  - 未实现盈亏：当前持仓的浮动盈亏
  - 总收益贡献 = 已实现 + 未实现

风险贡献：
  - 基于各品种交易金额占总交易金额的比例

依赖约束（architecture §5）：
    portfolio 可依赖 commons + market，不依赖其他业务模块。

使用方式::

    from qs.portfolio.attribution import PerformanceAttribution

    attr = PerformanceAttribution(portfolio)
    for sym, report in attr.by_symbol.items():
        print(f"{sym}: 收益贡献 {report.total_pnl:+.2f} ({report.return_contribution:+.2%})")
"""

from __future__ import annotations

from dataclasses import dataclass

from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio

__all__ = ["PerformanceAttribution", "SymbolAttribution"]


@dataclass(frozen=True)
class SymbolAttribution:
    """单品种归因报告。

    Attributes:
        symbol: 标的代码。
        realized_pnl: 已实现盈亏（来自卖出交易）。
        unrealized_pnl: 未实现盈亏（当前持仓浮动盈亏）。
        total_pnl: 总收益贡献 = realized + unrealized。
        return_contribution: 收益率贡献 = total_pnl / initial_cash。
        buy_volume: 买入总金额。
        sell_volume: 卖出总金额。
        num_trades: 交易笔数。
        num_winning: 盈利笔数。
        num_losing: 亏损笔数。
        weight_contribution: 风险权重贡献 = 交易金额占比。
    """

    symbol: Symbol
    realized_pnl: float
    unrealized_pnl: float
    total_pnl: float
    return_contribution: float
    buy_volume: float
    sell_volume: float
    num_trades: int
    num_winning: int
    num_losing: int
    weight_contribution: float


class PerformanceAttribution:
    """逐品种业绩归因。

    从 Portfolio 提取交易数据，按品种计算收益和风险贡献。
    """

    def __init__(self, portfolio: Portfolio) -> None:
        self._portfolio = portfolio
        self._initial_cash = portfolio.initial_cash
        self._by_symbol: dict[Symbol, SymbolAttribution] | None = None

    @property
    def by_symbol(self) -> dict[Symbol, SymbolAttribution]:
        """逐品种归因报告。"""
        if self._by_symbol is None:
            self._by_symbol = self._compute()
        return self._by_symbol

    def _compute(self) -> dict[Symbol, SymbolAttribution]:
        """计算归因。"""
        pf = self._portfolio
        symbols = {t.symbol for t in pf.trades}

        # 总交易金额（用于计算权重贡献）
        total_volume = sum(t.price * t.quantity for t in pf.trades)

        result: dict[Symbol, SymbolAttribution] = {}
        for sym in sorted(symbols):
            sym_trades = [t for t in pf.trades if t.symbol == sym]
            pos = pf.get_position(sym)

            # 已实现盈亏（来自 Position）
            realized = pos.realized_pnl

            # 未实现盈亏
            unrealized = pos.unrealized_pnl

            # 交易量
            buy_vol = sum(t.price * t.quantity for t in sym_trades if t.side == "buy")
            sell_vol = sum(t.price * t.quantity for t in sym_trades if t.side == "sell")

            # 盈亏笔数：重放 trades 追踪当时的平均成本
            winning = 0
            losing = 0
            avg_cost = 0.0
            qty = 0
            for t in sym_trades:
                if t.side == "buy":
                    old_mv = qty * avg_cost
                    qty += t.quantity
                    avg_cost = (
                        (old_mv + t.price * t.quantity + t.commission) / qty if qty > 0 else 0.0
                    )
                elif t.side == "sell" and avg_cost > 0:
                    pnl = (t.price - avg_cost) * t.quantity - t.commission - t.stamp_duty
                    if pnl >= 0:
                        winning += 1
                    else:
                        losing += 1
                    qty -= t.quantity
                    if qty == 0:
                        avg_cost = 0.0

            total_pnl = realized + unrealized
            weight = (buy_vol + sell_vol) / total_volume if total_volume > 0 else 0.0

            result[sym] = SymbolAttribution(
                symbol=sym,
                realized_pnl=realized,
                unrealized_pnl=unrealized,
                total_pnl=total_pnl,
                return_contribution=(
                    total_pnl / self._initial_cash if self._initial_cash > 0 else 0.0
                ),
                buy_volume=buy_vol,
                sell_volume=sell_vol,
                num_trades=len(sym_trades),
                num_winning=winning,
                num_losing=losing,
                weight_contribution=weight,
            )

        return result

    @property
    def top_performer(self) -> SymbolAttribution | None:
        """收益贡献最大的品种。"""
        if not self.by_symbol:
            return None
        return max(self.by_symbol.values(), key=lambda x: x.total_pnl)

    @property
    def worst_performer(self) -> SymbolAttribution | None:
        """收益贡献最小的品种。"""
        if not self.by_symbol:
            return None
        return min(self.by_symbol.values(), key=lambda x: x.total_pnl)

    def summary(self) -> str:
        """文本摘要。"""
        lines = ["品种归因报告:"]
        for sym, attr in self.by_symbol.items():
            lines.append(
                f"  {sym}: PnL {attr.total_pnl:+,.0f} "
                f"({attr.return_contribution:+.2%}) | "
                f"交易 {attr.num_trades}笔 | "
                f"权重 {attr.weight_contribution:.1%}"
            )
        return "\n".join(lines)
