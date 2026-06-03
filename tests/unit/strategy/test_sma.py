"""T4.1.1: Indicator + SMA 单元测试。"""

from __future__ import annotations

import pytest

from qs.strategy.indicators.base import Indicator
from qs.strategy.indicators.sma import SMA


class TestIndicatorABC:
    def test_cannot_instantiate(self) -> None:
        """TS-4: Indicator 是 ABC。"""
        with pytest.raises(TypeError):
            Indicator()  # type: ignore[abstract]


class TestSMA:
    def test_not_ready_before_period(self) -> None:
        """TS-1: 未满 warm-up 期 is_ready=False。"""
        sma = SMA(period=3)
        sma.update(10.0)
        sma.update(11.0)
        assert not sma.is_ready
        assert sma.value is None

    def test_ready_after_period(self) -> None:
        """TS-2: 满 period 后 is_ready=True。"""
        sma = SMA(period=3)
        sma.update(10.0)
        sma.update(11.0)
        sma.update(12.0)
        assert sma.is_ready
        assert sma.value is not None

    def test_value_correct(self) -> None:
        """TS-3: 增量更新正确。"""
        sma = SMA(period=3)
        sma.update(10.0)
        sma.update(11.0)
        sma.update(12.0)
        # SMA(3) = (10+11+12)/3 = 11.0
        assert abs(sma.value - 11.0) < 0.001

    def test_sliding_window(self) -> None:
        """滑动窗口：新值替换最旧值。"""
        sma = SMA(period=3)
        for v in [10.0, 11.0, 12.0, 13.0]:
            sma.update(v)
        # SMA(3) = (11+12+13)/3 = 12.0
        assert abs(sma.value - 12.0) < 0.001
