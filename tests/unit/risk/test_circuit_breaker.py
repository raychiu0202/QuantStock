"""CircuitBreaker 单元测试。"""

from __future__ import annotations

from qs.commons.types import Symbol
from qs.risk.circuit_breaker import CircuitBreaker, CircuitBreakerConfig


class TestCircuitBreakerConfig:
    def test_defaults(self) -> None:
        config = CircuitBreakerConfig()
        assert config.drop_threshold == 0.08

    def test_custom(self) -> None:
        config = CircuitBreakerConfig(drop_threshold=0.05)
        assert config.drop_threshold == 0.05


class TestCircuitBreakerCheck:
    def test_no_trigger(self) -> None:
        """跌幅未达阈值不触发。"""
        cb = CircuitBreaker(CircuitBreakerConfig(drop_threshold=0.08))
        # 跌 5%
        assert cb.check(Symbol("600519"), 9.5, 10.0) is False

    def test_trigger(self) -> None:
        """跌幅超过阈值触发。"""
        cb = CircuitBreaker(CircuitBreakerConfig(drop_threshold=0.08))
        # 跌 10%
        assert cb.check(Symbol("600519"), 9.0, 10.0) is True

    def test_exact_threshold(self) -> None:
        """刚好等于阈值触发。"""
        cb = CircuitBreaker(CircuitBreakerConfig(drop_threshold=0.08))
        # 跌 8%
        assert cb.check(Symbol("600519"), 9.2, 10.0) is True

    def test_price_goes_up(self) -> None:
        """价格上涨不触发。"""
        cb = CircuitBreaker(CircuitBreakerConfig(drop_threshold=0.08))
        assert cb.check(Symbol("600519"), 10.5, 10.0) is False

    def test_zero_open_price(self) -> None:
        """开盘价为 0 不触发（避免除零）。"""
        cb = CircuitBreaker(CircuitBreakerConfig(drop_threshold=0.08))
        assert cb.check(Symbol("600519"), 9.0, 0.0) is False


class TestCircuitBreakerState:
    def test_triggered_symbols_tracking(self) -> None:
        """触发的标被记录。"""
        cb = CircuitBreaker(CircuitBreakerConfig(drop_threshold=0.08))
        cb.check(Symbol("600519"), 9.0, 10.0)
        assert Symbol("600519") in cb.triggered_symbols

    def test_should_sell(self) -> None:
        """should_sell 正确判断。"""
        cb = CircuitBreaker(CircuitBreakerConfig(drop_threshold=0.08))
        cb.check(Symbol("600519"), 9.0, 10.0)
        assert cb.should_sell(Symbol("600519")) is True
        assert cb.should_sell(Symbol("000858")) is False

    def test_multiple_symbols(self) -> None:
        """多标的独立触发。"""
        cb = CircuitBreaker(CircuitBreakerConfig(drop_threshold=0.08))
        cb.check(Symbol("600519"), 9.0, 10.0)
        cb.check(Symbol("000858"), 45.0, 50.0)
        assert len(cb.triggered_symbols) == 2

    def test_reset(self) -> None:
        """reset 清除所有触发状态。"""
        cb = CircuitBreaker(CircuitBreakerConfig(drop_threshold=0.08))
        cb.check(Symbol("600519"), 9.0, 10.0)
        cb.reset()
        assert len(cb.triggered_symbols) == 0
        assert cb.should_sell(Symbol("600519")) is False

    def test_triggered_symbols_is_copy(self) -> None:
        """triggered_symbols 返回副本。"""
        cb = CircuitBreaker(CircuitBreakerConfig(drop_threshold=0.08))
        cb.check(Symbol("600519"), 9.0, 10.0)
        symbols = cb.triggered_symbols
        symbols.clear()
        assert len(cb.triggered_symbols) == 1
