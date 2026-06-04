"""CapitalLimitRule — 资金安全规则。

独立规则对象，可嵌入任意 RiskManager 使用。
三层保护：单笔限额 → 日累计限额 → 最大持仓市值。

依赖约束（architecture §5）：
    risk 可依赖 commons + market + portfolio，不依赖其他业务模块。

使用方式::

    from qs.risk.capital_limit import CapitalLimitRule, CapitalLimitConfig

    rule = CapitalLimitRule(
        CapitalLimitConfig(
            max_single_order=100000.0,
            max_daily_total=500000.0,
            max_position_value=800000.0,
        )
    )
    if rule.allow_order(amount, portfolio):
        ...
"""

from __future__ import annotations

from dataclasses import dataclass

from qs.portfolio.portfolio import Portfolio

__all__ = ["CapitalLimitConfig", "CapitalLimitRule"]


@dataclass(frozen=True)
class CapitalLimitConfig:
    """资金安全配置。

    Attributes:
        max_single_order: 单笔订单金额上限（元）。
        max_daily_total: 日累计下单金额上限（元）。
        max_position_value: 最大持仓市值（元）。
    """

    max_single_order: float = 100000.0
    max_daily_total: float = 500000.0
    max_position_value: float = 800000.0


class CapitalLimitRule:
    """资金安全规则：三层保护。

    1. 单笔限额：单笔不超过 max_single_order
    2. 日累计限额：当日累计不超过 max_daily_total
    3. 持仓上限：总持仓市值不超过 max_position_value
    """

    def __init__(self, config: CapitalLimitConfig) -> None:
        self._config = config
        self._daily_total: float = 0.0

    def allow_order(self, amount: float, portfolio: Portfolio) -> bool:
        """检查订单金额是否在安全范围内。

        Args:
            amount: 订单金额（元）。
            portfolio: 当前投资组合。

        Returns:
            True 表示允许下单。
        """
        # 1. 单笔限额
        if amount > self._config.max_single_order:
            return False

        # 2. 日累计限额
        if self._daily_total + amount > self._config.max_daily_total:
            return False

        # 3. 持仓上限
        position_value = sum(p.market_value for p in portfolio.positions.values())
        return position_value + amount <= self._config.max_position_value

    def record_order(self, amount: float) -> None:
        """记录已下单金额。"""
        self._daily_total += amount

    def reset_daily(self) -> None:
        """重置日累计（每日开盘时调用）。"""
        self._daily_total = 0.0

    @property
    def daily_total(self) -> float:
        """当日累计下单金额。"""
        return self._daily_total
