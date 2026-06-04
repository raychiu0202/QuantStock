"""CircuitBreaker — 熔断机制。

单品种日内跌幅超过阈值时触发熔断，自动生成卖出信号。

依赖约束（architecture §5）：
    risk 可依赖 commons + market + portfolio，不依赖其他业务模块。

使用方式::

    from qs.risk.circuit_breaker import CircuitBreaker, CircuitBreakerConfig

    cb = CircuitBreaker(CircuitBreakerConfig(drop_threshold=0.08))
    if cb.check(symbol, current_price, open_price):
        sell_signals = cb.generate_sell_signals(portfolio)
"""

from __future__ import annotations

from dataclasses import dataclass

from qs.commons.types import Symbol

__all__ = ["CircuitBreaker", "CircuitBreakerConfig"]


@dataclass(frozen=True)
class CircuitBreakerConfig:
    """熔断配置。

    Attributes:
        drop_threshold: 日内跌幅阈值（如 0.08 = 8%）。
    """

    drop_threshold: float = 0.08


class CircuitBreaker:
    """熔断：监控日内跌幅，超阈值触发清仓信号。

    A 股规则：涨跌停板 ±10%（ST ±5%）。
    熔断阈值一般设为 8%，在跌停前触发清仓。
    """

    def __init__(self, config: CircuitBreakerConfig | None = None) -> None:
        self._config = config or CircuitBreakerConfig()
        self._triggered_symbols: set[Symbol] = set()

    def check(self, symbol: Symbol, current_price: float, open_price: float) -> bool:
        """检查是否触发熔断。

        Args:
            symbol: 标的代码。
            current_price: 当前价格。
            open_price: 开盘价。

        Returns:
            True 表示触发熔断。
        """
        if open_price <= 0:
            return False
        drop_pct = (open_price - current_price) / open_price
        if drop_pct >= self._config.drop_threshold:
            self._triggered_symbols.add(symbol)
            return True
        return False

    def should_sell(self, symbol: Symbol) -> bool:
        """判断某标的是否需要卖出。"""
        return symbol in self._triggered_symbols

    def reset(self) -> None:
        """重置熔断状态（每日开盘时调用）。"""
        self._triggered_symbols.clear()

    @property
    def triggered_symbols(self) -> set[Symbol]:
        """已触发熔断的标的集合。"""
        return set(self._triggered_symbols)
