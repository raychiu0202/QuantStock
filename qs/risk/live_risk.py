"""LiveRiskManager — 实盘风控管理器。

在 BasicRiskManager 基础上增加实盘专用的监控规则：
- 单笔金额上限
- 日下单次数限制
- 心跳检测

依赖约束（architecture §5）：
    risk 可依赖 commons + market + portfolio，不依赖其他业务模块。

使用方式::

    from qs.risk.live_risk import LiveRiskManager, LiveRiskRules
    from qs.risk.basic import RiskRules

    rm = LiveRiskManager(
        rules=RiskRules(),
        live_rules=LiveRiskRules(max_order_amount=500000.0),
    )
    order = rm.check(signal, portfolio, price)
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from qs.broker.order import Order
from qs.commons.signal import Signal
from qs.portfolio.portfolio import Portfolio
from qs.risk.base import RiskManager
from qs.risk.basic import BasicRiskManager, RiskRules

__all__ = ["LiveRiskManager", "LiveRiskRules"]


@dataclass(frozen=True)
class LiveRiskRules:
    """实盘风控规则配置。

    Attributes:
        max_order_amount: 单笔订单金额上限（元）。
        daily_order_limit: 每日最大下单次数。
        heartbeat_timeout: 心跳超时（秒），超过则停止交易。
    """

    max_order_amount: float = 500000.0
    daily_order_limit: int = 20
    heartbeat_timeout: int = 60


class LiveRiskManager(RiskManager):
    """实盘风控管理器：基础风控 + 实盘专用规则。

    在 BasicRiskManager 的 5 条基础规则之上，增加：
    1. 单笔金额上限
    2. 日下单次数限制
    3. 心跳检测（超时则停止）
    """

    def __init__(
        self,
        rules: RiskRules,
        live_rules: LiveRiskRules | None = None,
        next_order_id: int = 1,
    ) -> None:
        self._basic = BasicRiskManager(rules, next_order_id)
        self._live_rules = live_rules or LiveRiskRules()
        self._daily_order_count = 0
        self._last_heartbeat: float = time.time()

    def check(self, signal: Signal, portfolio: Portfolio, price: float) -> Order | None:
        """先过实盘规则，再过基础规则。"""
        # 心跳检测
        if self._heartbeat_exceeded():
            return None

        # 日下单次数
        if self._daily_order_count >= self._live_rules.daily_order_limit:
            return None

        # 单笔金额上限
        order_amount = abs(signal.quantity) * price
        if order_amount > self._live_rules.max_order_amount:
            return None

        # 委托基础风控
        order = self._basic.check(signal, portfolio, price)
        if order is not None:
            self._daily_order_count += 1
        return order

    def should_stop(self, portfolio: Portfolio) -> bool:
        """基础风控 stop 或心跳超时。"""
        if self._heartbeat_exceeded():
            return True
        return self._basic.should_stop(portfolio)

    def heartbeat(self) -> None:
        """更新心跳时间戳。"""
        self._last_heartbeat = time.time()

    def reset_daily(self) -> None:
        """重置日计数（每日开盘时调用）。"""
        self._daily_order_count = 0

    @property
    def daily_order_count(self) -> int:
        """当日下单次数。"""
        return self._daily_order_count

    def _heartbeat_exceeded(self) -> bool:
        """检查心跳是否超时。"""
        return (time.time() - self._last_heartbeat) > self._live_rules.heartbeat_timeout
