"""qs/strategy/indicators/atr.py 单元测试。"""

from __future__ import annotations

import pytest

from qs.strategy.indicators.atr import ATR


class TestATRValidation:
    def test_update_raises(self) -> None:
        """update(value) 应抛 NotImplementedError。"""
        atr = ATR(14)
        with pytest.raises(NotImplementedError, match="update_bar"):
            atr.update(10.0)


class TestATRWarmUp:
    def test_not_ready_before_period(self) -> None:
        """预热期内 is_ready=False，value=None。"""
        atr = ATR(3)
        atr.update_bar(10.0, 9.0, 9.5)
        assert not atr.is_ready
        assert atr.value is None

        atr.update_bar(11.0, 9.5, 10.5)
        assert not atr.is_ready

    def test_ready_after_period(self) -> None:
        """填满 period 后 is_ready=True。"""
        atr = ATR(3)
        atr.update_bar(10.0, 9.0, 9.5)
        atr.update_bar(11.0, 9.5, 10.5)
        atr.update_bar(12.0, 10.5, 11.0)
        # count == period，首次计算出 ATR，但 is_ready 需要 count > period
        assert atr.value is not None  # 首次计算
        assert not atr.is_ready  # count == period，还没超过

        atr.update_bar(11.5, 10.0, 10.5)
        assert atr.is_ready


class TestATRValues:
    def test_manual_calculation(self) -> None:
        """手动验证 ATR 值。"""
        atr = ATR(3)
        # Bar 1: H=10, L=9, C=9.5, no prev_close → TR = 1.0
        atr.update_bar(10.0, 9.0, 9.5)
        # Bar 2: H=11, L=9.5, C=10.5 → TR = max(1.5, |11-9.5|, |9.5-9.5|) = 1.5
        atr.update_bar(11.0, 9.5, 10.5)
        # Bar 3: H=12, L=10.5, C=11.0 → TR = max(1.5, |12-10.5|, |10.5-10.5|) = 1.5
        atr.update_bar(12.0, 10.5, 11.0)

        # ATR = (1.0 + 1.5 + 1.5) / 3 = 1.333...
        assert atr.value is not None
        assert abs(atr.value - 4.0 / 3) < 1e-6

    def test_wilder_smoothing(self) -> None:
        """验证 Wilder 平滑公式。"""
        atr = ATR(3)
        atr.update_bar(10.0, 9.0, 9.5)
        atr.update_bar(11.0, 9.5, 10.5)
        atr.update_bar(12.0, 10.5, 11.0)

        initial_atr = atr.value
        assert initial_atr is not None

        # Bar 4: H=11.5, L=10.0, C=10.5 → TR = max(1.5, |11.5-11|, |10-11|) = 1.5
        atr.update_bar(11.5, 10.0, 10.5)

        # Wilder: ATR = (prev_atr * (period-1) + TR) / period
        expected = (initial_atr * 2 + 1.5) / 3
        assert abs(atr.value - expected) < 1e-6

    def test_true_range_with_gap(self) -> None:
        """验证跳空缺口时的 True Range 计算。"""
        atr = ATR(3)
        atr.update_bar(10.0, 9.0, 9.5)
        # 跳空高开: prev_close=9.5, H=12, L=11, C=11.5
        # TR = max(12-11, |12-9.5|, |11-9.5|) = max(1, 2.5, 1.5) = 2.5
        atr.update_bar(12.0, 11.0, 11.5)
        atr.update_bar(12.5, 11.5, 12.0)

        # TRs: 1.0, 2.5, 1.0 → ATR = 4.5/3 = 1.5
        assert atr.value is not None
        assert abs(atr.value - 1.5) < 1e-6
