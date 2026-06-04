"""PortfolioRiskManager — 组合级风控管理器。

在 BasicRiskManager 的 5 条单品种规则基础上，增加组合维度规则：
1. 总仓位上限：所有持仓总市值 ≤ equity × max_total_exposure
2. 单品种权重上限：单品种市值 ≤ equity × max_symbol_weight
3. 行业集中度限制：某行业总持仓 ≤ equity × max_sector_weight（需 SectorClassifier）

用于多品种组合回测，防止单品种过度集中或总仓位过高。

依赖约束（architecture §5）：
    risk 可依赖 commons + market + portfolio，不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from qs.broker.order import Order
from qs.commons.signal import Signal
from qs.portfolio.portfolio import Portfolio
from qs.risk.basic import BasicRiskManager, RiskRules

if TYPE_CHECKING:
    from qs.market.sector import SectorClassifier

__all__ = ["PortfolioRiskManager", "PortfolioRiskRules"]


@dataclass(frozen=True)
class PortfolioRiskRules:
    """组合级风控规则配置。

    Attributes:
        base_rules: 基础风控规则（单品种级别）。
        max_total_exposure: 总仓位上限（0~1），所有持仓市值占权益的最大比例。
        max_symbol_weight: 单品种权重上限（0~1），单品种市值占权益的最大比例。
        max_sector_weight: 行业集中度上限（0~1），同一行业持仓市值占权益的最大比例。
            仅在注入 SectorClassifier 时生效。
    """

    base_rules: RiskRules = RiskRules()
    max_total_exposure: float = 1.0
    max_symbol_weight: float = 1.0
    max_sector_weight: float = 1.0


class PortfolioRiskManager(BasicRiskManager):
    """组合级风控管理器。

    继承 BasicRiskManager 的全部规则，在买入时额外检查：
    - R6: 总仓位上限
    - R7: 单品种权重上限
    - R8: 行业集中度限制（需注入 SectorClassifier）

    超限时自动缩减买入数量（而非直接拒绝），让策略尽可能成交。
    """

    def __init__(
        self,
        rules: PortfolioRiskRules,
        sector_classifier: SectorClassifier | None = None,
        next_order_id: int = 1,
    ) -> None:
        super().__init__(rules.base_rules, next_order_id)
        self._portfolio_rules = rules
        self._sector_classifier = sector_classifier

    def check(self, signal: Signal, portfolio: Portfolio, price: float) -> Order | None:
        """组合级风控检查。"""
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

        # R6: 总仓位上限 — 计算剩余可投入额度
        equity = portfolio.current_equity
        max_total = equity * self._portfolio_rules.max_total_exposure
        current_total = self._total_position_value(portfolio)
        remaining_total = max_total - current_total

        if remaining_total <= 0:
            return None

        max_qty_by_total = int(remaining_total / price) if price > 0 else 0
        quantity = min(quantity, max_qty_by_total)

        # R7: 单品种权重上限
        max_symbol = equity * self._portfolio_rules.max_symbol_weight
        existing = self._get_position_value(portfolio, signal.symbol)
        remaining_symbol = max_symbol - existing

        if remaining_symbol <= 0:
            return None

        max_qty_by_symbol = int(remaining_symbol / price) if price > 0 else 0
        quantity = min(quantity, max_qty_by_symbol)

        # R8: 行业集中度限制
        if self._sector_classifier is not None and self._portfolio_rules.max_sector_weight < 1.0:
            sector = self._sector_classifier.classify(signal.symbol)
            max_sector = equity * self._portfolio_rules.max_sector_weight
            current_sector = self._sector_exposure(portfolio, sector)
            remaining_sector = max_sector - current_sector

            if remaining_sector <= 0:
                return None

            max_qty_by_sector = int(remaining_sector / price) if price > 0 else 0
            quantity = min(quantity, max_qty_by_sector)

        # R1: 基础仓位上限
        max_invest = equity * self._rules.max_position_pct
        available = max_invest - existing
        max_qty_by_value = int(available / price) if price > 0 else 0
        quantity = min(quantity, max_qty_by_value)

        # R2: 手数校验
        quantity = (quantity // 100) * 100
        if quantity < 100:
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
        quantity = (quantity // 100) * 100
        if quantity < 100:
            return None

        return self._create_order(signal, "sell", quantity)

    @staticmethod
    def _total_position_value(portfolio: Portfolio) -> float:
        """所有持仓的总市值。"""
        return sum(p.market_value for p in portfolio.positions.values())

    def _sector_exposure(self, portfolio: Portfolio, sector: str) -> float:
        """计算某行业的持仓总市值。"""
        if self._sector_classifier is None:
            return 0.0
        total = 0.0
        for sym, pos in portfolio.positions.items():
            if self._sector_classifier.classify(sym) == sector:
                total += pos.market_value
        return total
