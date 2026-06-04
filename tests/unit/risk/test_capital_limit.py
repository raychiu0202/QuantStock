"""CapitalLimitRule 单元测试。"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.trade import Trade
from qs.risk.capital_limit import CapitalLimitConfig, CapitalLimitRule


def _portfolio_with_position() -> Portfolio:
    """创建一个有持仓的 Portfolio。"""
    pf = Portfolio.create(initial_cash=100000.0)
    pf.apply_trade(
        Trade(
            order_id=1,
            timestamp=datetime(2024, 1, 1, tzinfo=ZoneInfo("Asia/Shanghai")),
            symbol=Symbol("600519"),
            side="buy",
            price=10.0,
            quantity=1000,
            commission=30.0,
            stamp_duty=0.0,
        )
    )
    return pf


class TestCapitalLimitConfig:
    def test_defaults(self) -> None:
        config = CapitalLimitConfig()
        assert config.max_single_order == 100000.0
        assert config.max_daily_total == 500000.0
        assert config.max_position_value == 800000.0


class TestSingleOrderLimit:
    def test_within_limit(self) -> None:
        """单笔金额在限额内通过。"""
        pf = Portfolio.create(initial_cash=1000000.0)
        rule = CapitalLimitRule(CapitalLimitConfig(max_single_order=50000.0))
        assert rule.allow_order(50000.0, pf) is True

    def test_exceeds_limit(self) -> None:
        """单笔金额超限被拒。"""
        pf = Portfolio.create(initial_cash=1000000.0)
        rule = CapitalLimitRule(CapitalLimitConfig(max_single_order=50000.0))
        assert rule.allow_order(60000.0, pf) is False

    def test_exact_limit(self) -> None:
        """刚好等于限额通过。"""
        pf = Portfolio.create(initial_cash=1000000.0)
        rule = CapitalLimitRule(CapitalLimitConfig(max_single_order=50000.0))
        assert rule.allow_order(50000.0, pf) is True


class TestDailyTotalLimit:
    def test_within_daily_total(self) -> None:
        """日累计在限额内通过。"""
        pf = Portfolio.create(initial_cash=1000000.0)
        rule = CapitalLimitRule(CapitalLimitConfig(max_daily_total=100000.0))
        assert rule.allow_order(50000.0, pf) is True
        rule.record_order(50000.0)
        assert rule.allow_order(50000.0, pf) is True

    def test_exceeds_daily_total(self) -> None:
        """日累计超限被拒。"""
        pf = Portfolio.create(initial_cash=1000000.0)
        rule = CapitalLimitRule(CapitalLimitConfig(max_daily_total=100000.0))
        rule.record_order(80000.0)
        assert rule.allow_order(30000.0, pf) is False

    def test_daily_total_tracking(self) -> None:
        """daily_total 正确追踪。"""
        rule = CapitalLimitRule(CapitalLimitConfig())
        assert rule.daily_total == 0.0
        rule.record_order(50000.0)
        assert rule.daily_total == 50000.0

    def test_reset_daily(self) -> None:
        """reset_daily 重置累计。"""
        rule = CapitalLimitRule(CapitalLimitConfig())
        rule.record_order(50000.0)
        rule.reset_daily()
        assert rule.daily_total == 0.0


class TestPositionValueLimit:
    def test_within_position_limit(self) -> None:
        """持仓市值在限额内通过。"""
        pf = _portfolio_with_position()
        # 持仓市值 = 1000 × 10.0 = 10000
        rule = CapitalLimitRule(CapitalLimitConfig(max_position_value=50000.0))
        assert rule.allow_order(30000.0, pf) is True

    def test_exceeds_position_limit(self) -> None:
        """持仓市值超限被拒。"""
        pf = _portfolio_with_position()
        pf.update_market_price(Symbol("600519"), 10.0)  # 持仓市值 = 10000
        rule = CapitalLimitRule(CapitalLimitConfig(max_position_value=15000.0))
        # 当前持仓 10000，加 6000 = 16000 > 15000
        assert rule.allow_order(6000.0, pf) is False
