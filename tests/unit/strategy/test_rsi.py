"""T4.1.3: RSI 单元测试。"""

from __future__ import annotations

from qs.strategy.indicators.rsi import RSI


class TestRSI:
    def test_not_ready_before_period(self) -> None:
        rsi = RSI(period=5)
        for v in [10.0, 11.0, 12.0, 11.5]:
            rsi.update(v)
        assert not rsi.is_ready
        assert rsi.value is None

    def test_ready_after_period_plus_one(self) -> None:
        """需要 period+1 个数据点（第一个用于算 delta）。"""
        rsi = RSI(period=5)
        values = [10.0, 11.0, 12.0, 11.0, 10.0, 11.0]
        for v in values:
            rsi.update(v)
        assert rsi.is_ready
        assert rsi.value is not None

    def test_range_0_to_100(self) -> None:
        """RSI 在 [0, 100] 范围内。"""
        rsi = RSI(period=5)
        values = [44, 44.34, 44.09, 43.61, 42.67, 43.25, 43.83, 44.34, 44.56, 44.67]
        for v in values:
            rsi.update(v)
        assert rsi.is_ready
        assert 0 <= rsi.value <= 100

    def test_all_gains_rsi_100(self) -> None:
        """持续上涨 RSI = 100。"""
        rsi = RSI(period=3)
        for v in [10.0, 11.0, 12.0, 13.0, 14.0]:
            rsi.update(v)
        assert rsi.is_ready
        assert abs(rsi.value - 100.0) < 0.001

    def test_all_losses_rsi_0(self) -> None:
        """持续下跌 RSI = 0。"""
        rsi = RSI(period=3)
        for v in [14.0, 13.0, 12.0, 11.0, 10.0]:
            rsi.update(v)
        assert rsi.is_ready
        assert abs(rsi.value - 0.0) < 0.001
