"""T3.3.1: BasicRiskManager 单元测试。"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from qs.commons.signal import Signal
from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.trade import Trade
from qs.risk.base import RiskManager
from qs.risk.basic import BasicRiskManager, RiskRules

_SHANGHAI = ZoneInfo("Asia/Shanghai")


def _long_signal(quantity: int = 100, symbol: str = "510300") -> Signal:
    return Signal(
        timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
        symbol=Symbol(symbol),
        direction="long",
        quantity=quantity,
        reason="test signal",
    )


def _sell_signal(quantity: int = 100) -> Signal:
    return Signal(
        timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
        symbol=Symbol("510300"),
        direction="long",
        quantity=-quantity,  # 负数表示卖出
        reason="sell signal",
    )


class TestRiskManagerABC:
    def test_cannot_instantiate(self) -> None:
        """TS-7: RiskManager 是 ABC。"""
        with pytest.raises(TypeError):
            RiskManager()  # type: ignore[abstract]


class TestNormalPass:
    def test_signal_passes(self) -> None:
        """TS-6: 正常信号通过。"""
        pf = Portfolio.create(initial_cash=100000.0)
        rm = BasicRiskManager(RiskRules())
        order = rm.check(_long_signal(100), pf, price=10.0)
        assert order is not None
        assert order.quantity == 100
        assert order.side == "buy"


class TestPositionLimit:
    def test_reduces_quantity(self) -> None:
        """TS-1: 仓位上限超限则缩减数量。"""
        pf = Portfolio.create(initial_cash=100000.0)
        rules = RiskRules(max_position_pct=0.1)  # 最多投 10%
        rm = BasicRiskManager(rules)
        # price=10.0, cash=100000, max_invest=10000 → max_qty=1000 → floor to 1000
        order = rm.check(_long_signal(5000), pf, price=10.0)
        assert order is not None
        assert order.quantity <= 1000
        assert order.quantity % 100 == 0


class TestLotSize:
    def test_rounds_to_hundred(self) -> None:
        """TS-2: 手数校验调整到 100 整数倍。"""
        pf = Portfolio.create(initial_cash=100000.0)
        rm = BasicRiskManager(RiskRules())
        order = rm.check(_long_signal(150), pf, price=10.0)
        assert order is not None
        assert order.quantity == 100  # 向下取整到 100

    def test_rejects_below_hundred(self) -> None:
        """不足 100 股拒绝。"""
        pf = Portfolio.create(initial_cash=100000.0)
        rm = BasicRiskManager(RiskRules())
        order = rm.check(_long_signal(50), pf, price=10.0)
        assert order is None


class TestSellValidation:
    def test_rejects_over_position(self) -> None:
        """TS-3: 卖出超过持仓拒绝。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(
            Trade(
                order_id=1,
                timestamp=datetime(2024, 1, 1, tzinfo=_SHANGHAI),
                symbol=Symbol("510300"),
                side="buy",
                price=10.0,
                quantity=100,
                commission=3.0,
                stamp_duty=0.0,
            )
        )
        rm = BasicRiskManager(RiskRules())
        # 持有 100，尝试卖出 200
        order = rm.check(_sell_signal(200), pf, price=10.0)
        assert order is None

    def test_sell_within_position_passes(self) -> None:
        """卖出不超过持仓通过。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(
            Trade(
                order_id=1,
                timestamp=datetime(2024, 1, 1, tzinfo=_SHANGHAI),
                symbol=Symbol("510300"),
                side="buy",
                price=10.0,
                quantity=200,
                commission=6.0,
                stamp_duty=0.0,
            )
        )
        rm = BasicRiskManager(RiskRules())
        order = rm.check(_sell_signal(100), pf, price=10.0)
        assert order is not None
        assert order.side == "sell"


class TestDailyLossLimit:
    def test_rejects_after_loss(self) -> None:
        """TS-4: 单日止损触发后拒绝。"""
        pf = Portfolio.create(initial_cash=100000.0)
        # 买入 9000 股 @ 10.0，花费约 90000
        pf.apply_trade(
            Trade(
                order_id=1,
                timestamp=datetime(2024, 1, 1, tzinfo=_SHANGHAI),
                symbol=Symbol("510300"),
                side="buy",
                price=10.0,
                quantity=9000,
                commission=270.0,
                stamp_duty=0.0,
            )
        )
        # 价格跌到 9.3: equity ≈ 8730 + 83700 = 92430, loss ≈ 7.6%
        pf.update_market_price(Symbol("510300"), 9.3)
        rules = RiskRules(daily_loss_limit=0.05)
        rm = BasicRiskManager(rules)
        order = rm.check(_long_signal(100), pf, price=9.3)
        assert order is None


class TestMaxDrawdown:
    def test_should_stop(self) -> None:
        """TS-5: 最大回撤触发 should_stop=True。"""
        pf = Portfolio.create(initial_cash=100000.0)
        # 买入 9000 股 @ 10.0
        pf.apply_trade(
            Trade(
                order_id=1,
                timestamp=datetime(2024, 1, 1, tzinfo=_SHANGHAI),
                symbol=Symbol("510300"),
                side="buy",
                price=10.0,
                quantity=9000,
                commission=270.0,
                stamp_duty=0.0,
            )
        )
        # 价格跌到 7.5: equity ≈ 9730 + 67500 = 77230, drawdown ≈ 22.8%
        pf.update_market_price(Symbol("510300"), 7.5)
        rules = RiskRules(max_drawdown=0.20)
        rm = BasicRiskManager(rules)
        assert rm.should_stop(pf)

    def test_should_not_stop(self) -> None:
        """回撤在阈值内 should_stop=False。"""
        pf = Portfolio.create(initial_cash=100000.0)
        rules = RiskRules(max_drawdown=0.20)
        rm = BasicRiskManager(rules)
        assert not rm.should_stop(pf)
