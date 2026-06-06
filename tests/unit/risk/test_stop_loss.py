"""qs/risk/stop_loss.py 单元测试。"""

from __future__ import annotations

from qs.commons.types import Symbol
from qs.risk.stop_loss import StopLossConfig, StopLossManager

_SYMBOL = Symbol("510300")


class TestFixedStopLoss:
    def test_triggers_when_price_drops_below_threshold(self) -> None:
        """TSL-1: 买入后价格下跌超过 5% → 触发止损。"""
        mgr = StopLossManager(StopLossConfig(stop_loss_pct=0.05, use_trailing=False))
        mgr.on_buy(_SYMBOL, price=10.0, quantity=100)

        # 跌到 9.6 → 亏损 4%，不触发
        assert mgr.check(_SYMBOL, high=9.8, low=9.6) is None

        # 跌到 9.4 → 亏损 6%，触发
        result = mgr.check(_SYMBOL, high=9.6, low=9.4)
        assert result == "stop_loss"

    def test_does_not_trigger_when_price_stays_above(self) -> None:
        """价格小幅下跌不触发。"""
        mgr = StopLossManager(StopLossConfig(stop_loss_pct=0.05, use_trailing=False))
        mgr.on_buy(_SYMBOL, price=10.0, quantity=100)

        assert mgr.check(_SYMBOL, high=10.2, low=9.8) is None


class TestFixedTakeProfit:
    def test_triggers_when_price_rises_above_threshold(self) -> None:
        """TSL-2: 买入后价格上涨超过 10% → 触发止盈。"""
        mgr = StopLossManager(StopLossConfig(take_profit_pct=0.10, use_trailing=False))
        mgr.on_buy(_SYMBOL, price=10.0, quantity=100)

        # 涨到 10.8 → 8%，不触发
        assert mgr.check(_SYMBOL, high=10.8, low=10.5) is None

        # 涨到 11.2 → 12%，触发
        result = mgr.check(_SYMBOL, high=11.2, low=10.8)
        assert result == "take_profit"


class TestTrailingStop:
    def test_triggers_when_price_retraces_from_high(self) -> None:
        """TSL-3: 价格先涨后回落 3% → 触发移动止盈。"""
        mgr = StopLossManager(StopLossConfig(trailing_stop_pct=0.03, use_trailing=True))
        mgr.on_buy(_SYMBOL, price=10.0, quantity=100)

        # 涨到 11.0
        mgr.check(_SYMBOL, high=11.0, low=10.8)
        # 从 11.0 回撤 3% = 10.67，low=10.6 触发
        result = mgr.check(_SYMBOL, high=10.9, low=10.6)
        assert result == "trailing_stop"

    def test_no_trigger_when_retracement_is_small(self) -> None:
        """小幅回撤不触发。"""
        mgr = StopLossManager(StopLossConfig(trailing_stop_pct=0.03, use_trailing=True))
        mgr.on_buy(_SYMBOL, price=10.0, quantity=100)

        # 涨到 11.0
        mgr.check(_SYMBOL, high=11.0, low=10.8)
        # 从 11.0 回撤到 10.8 → 1.8%，不触发
        assert mgr.check(_SYMBOL, high=10.9, low=10.8) is None


class TestGeneral:
    def test_no_trigger_returns_none(self) -> None:
        """TSL-4: 未触发返回 None。"""
        mgr = StopLossManager(StopLossConfig(stop_loss_pct=0.05, use_trailing=False))
        mgr.on_buy(_SYMBOL, price=10.0, quantity=100)
        assert mgr.check(_SYMBOL, high=10.5, low=9.8) is None

    def test_sell_clears_state(self) -> None:
        """TSL-5: 卖出后状态清理。"""
        mgr = StopLossManager()
        mgr.on_buy(_SYMBOL, price=10.0, quantity=100)
        mgr.on_sell(_SYMBOL)
        # 无持仓时 check 返回 None
        assert mgr.check(_SYMBOL, high=5.0, low=5.0) is None

    def test_no_position_returns_none(self) -> None:
        """TSL-6: 无持仓时 check 返回 None。"""
        mgr = StopLossManager()
        assert mgr.check(_SYMBOL, high=10.0, low=9.0) is None

    def test_stop_price_is_correct(self) -> None:
        """TSL-7: stop_price 返回正确止损价。"""
        mgr = StopLossManager(StopLossConfig(stop_loss_pct=0.05, use_trailing=False))
        mgr.on_buy(_SYMBOL, price=10.0, quantity=100)
        assert mgr.stop_price(_SYMBOL) == 9.5

    def test_stop_price_none_without_position(self) -> None:
        """无持仓时 stop_price 返回 None。"""
        mgr = StopLossManager()
        assert mgr.stop_price(_SYMBOL) is None

    def test_stop_loss_takes_priority_over_trailing(self) -> None:
        """同时触发止损和移动止盈时，止损优先。"""
        mgr = StopLossManager(
            StopLossConfig(stop_loss_pct=0.05, trailing_stop_pct=0.03, use_trailing=True)
        )
        mgr.on_buy(_SYMBOL, price=10.0, quantity=100)
        # 涨到 11.0
        mgr.check(_SYMBOL, high=11.0, low=10.8)
        # 然后暴跌到止损以下
        result = mgr.check(_SYMBOL, high=9.8, low=9.0)
        assert result == "stop_loss"
