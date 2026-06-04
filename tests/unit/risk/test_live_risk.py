"""LiveRiskManager 单元测试。"""

from __future__ import annotations

import time
from datetime import datetime
from zoneinfo import ZoneInfo

from qs.commons.signal import Signal
from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio
from qs.risk.base import RiskManager
from qs.risk.basic import RiskRules
from qs.risk.live_risk import LiveRiskManager, LiveRiskRules

_SHANGHAI = ZoneInfo("Asia/Shanghai")


def _buy_signal(quantity: int = 100) -> Signal:
    return Signal(
        timestamp=datetime(2024, 6, 1, tzinfo=_SHANGHAI),
        symbol=Symbol("600519"),
        direction="long",
        quantity=quantity,
        reason="test buy",
    )


def _sell_signal(quantity: int = 100) -> Signal:
    return Signal(
        timestamp=datetime(2024, 6, 1, tzinfo=_SHANGHAI),
        symbol=Symbol("600519"),
        direction="long",
        quantity=-quantity,
        reason="test sell",
    )


class TestLiveRiskRules:
    def test_defaults(self) -> None:
        rules = LiveRiskRules()
        assert rules.max_order_amount == 500000.0
        assert rules.daily_order_limit == 20
        assert rules.heartbeat_timeout == 60

    def test_custom(self) -> None:
        rules = LiveRiskRules(max_order_amount=100000.0, daily_order_limit=5)
        assert rules.max_order_amount == 100000.0
        assert rules.daily_order_limit == 5


class TestLiveRiskManagerCheck:
    def test_normal_signal_passes(self) -> None:
        """正常信号通过基础 + 实盘规则。"""
        pf = Portfolio.create(initial_cash=100000.0)
        rm = LiveRiskManager(RiskRules())
        order = rm.check(_buy_signal(100), pf, price=10.0)
        assert order is not None
        assert order.quantity == 100

    def test_order_amount_exceeded(self) -> None:
        """单笔金额超限被拒绝。"""
        pf = Portfolio.create(initial_cash=1000000.0)
        live_rules = LiveRiskRules(max_order_amount=1000.0)
        rm = LiveRiskManager(RiskRules(), live_rules)
        # 100 股 × 10.0 = 1000 元，刚好不超过
        order = rm.check(_buy_signal(100), pf, price=10.0)
        assert order is not None
        # 200 股 × 10.0 = 2000 元，超过 1000 限额
        order = rm.check(_buy_signal(200), pf, price=10.0)
        assert order is None

    def test_daily_order_limit(self) -> None:
        """日下单次数超限被拒绝。"""
        pf = Portfolio.create(initial_cash=1000000.0)
        live_rules = LiveRiskRules(daily_order_limit=2)
        rm = LiveRiskManager(RiskRules(), live_rules)
        # 前 2 笔通过
        assert rm.check(_buy_signal(100), pf, price=10.0) is not None
        assert rm.check(_buy_signal(100), pf, price=10.0) is not None
        # 第 3 笔被拒
        assert rm.check(_buy_signal(100), pf, price=10.0) is None

    def test_daily_order_count_tracks(self) -> None:
        """daily_order_count 正确追踪。"""
        pf = Portfolio.create(initial_cash=1000000.0)
        rm = LiveRiskManager(RiskRules())
        assert rm.daily_order_count == 0
        rm.check(_buy_signal(100), pf, price=10.0)
        assert rm.daily_order_count == 1

    def test_reset_daily(self) -> None:
        """reset_daily 重置日计数。"""
        pf = Portfolio.create(initial_cash=1000000.0)
        rm = LiveRiskManager(RiskRules())
        rm.check(_buy_signal(100), pf, price=10.0)
        assert rm.daily_order_count == 1
        rm.reset_daily()
        assert rm.daily_order_count == 0

    def test_is_risk_manager(self) -> None:
        """LiveRiskManager 是 RiskManager 子类。"""
        rm = LiveRiskManager(RiskRules())
        assert isinstance(rm, RiskManager)


class TestLiveRiskManagerHeartbeat:
    def test_heartbeat_updates(self) -> None:
        """heartbeat() 更新时间戳。"""
        rm = LiveRiskManager(RiskRules(), LiveRiskRules(heartbeat_timeout=1))
        rm._last_heartbeat = 0.0  # 模拟很久以前
        assert rm._heartbeat_exceeded()
        rm.heartbeat()
        assert not rm._heartbeat_exceeded()

    def test_heartbeat_timeout_rejects(self) -> None:
        """心跳超时拒绝信号。"""
        pf = Portfolio.create(initial_cash=100000.0)
        live_rules = LiveRiskRules(heartbeat_timeout=0)  # 立即超时
        rm = LiveRiskManager(RiskRules(), live_rules)
        time.sleep(0.01)
        order = rm.check(_buy_signal(100), pf, price=10.0)
        assert order is None

    def test_heartbeat_timeout_stops(self) -> None:
        """心跳超时触发 should_stop。"""
        pf = Portfolio.create(initial_cash=100000.0)
        live_rules = LiveRiskRules(heartbeat_timeout=0)
        rm = LiveRiskManager(RiskRules(), live_rules)
        time.sleep(0.01)
        assert rm.should_stop(pf)

    def test_should_stop_delegates_to_basic(self) -> None:
        """should_stop 委托给基础风控。"""
        pf = Portfolio.create(initial_cash=100000.0)
        rm = LiveRiskManager(RiskRules(max_drawdown=0.20), LiveRiskRules(heartbeat_timeout=9999))
        assert not rm.should_stop(pf)
