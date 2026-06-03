"""T3.3.1: RiskManager 抽象基类。

依赖约束（architecture §5）：
    risk 可依赖 commons + market + portfolio，不依赖其他业务模块。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from qs.broker.order import Order
from qs.commons.signal import Signal
from qs.portfolio.portfolio import Portfolio

__all__ = ["RiskManager"]


class RiskManager(ABC):
    """风控管理器抽象基类。

    在 Signal → Order 之间做"安检"，拦截不合规信号。
    """

    @abstractmethod
    def check(self, signal: Signal, portfolio: Portfolio, price: float) -> Order | None:
        """检查信号是否合规。

        Args:
            signal: 交易信号。
            portfolio: 当前投资组合。
            price: 当前市价。

        Returns:
            合规返回 Order，否则返回 None。
        """

    @abstractmethod
    def should_stop(self, portfolio: Portfolio) -> bool:
        """检查是否应停止回测（如最大回撤触发）。"""
