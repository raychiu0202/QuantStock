"""qs/strategy/indicators/high_low_channel.py 单元测试。"""

from __future__ import annotations

import pytest

from qs.strategy.indicators.high_low_channel import HighLowChannel


class TestHighLowChannelValidation:
    def test_update_raises(self) -> None:
        """update(value) 应抛 NotImplementedError。"""
        ch = HighLowChannel(20)
        with pytest.raises(NotImplementedError, match="update_bar"):
            ch.update(10.0)


class TestHighLowChannelWarmUp:
    def test_not_ready_before_period(self) -> None:
        """预热期内 is_ready=False，highest/lowest=None。"""
        ch = HighLowChannel(3)
        ch.update_bar(10.0, 9.0)
        assert not ch.is_ready
        assert ch.highest is None
        assert ch.lowest is None

    def test_ready_at_period(self) -> None:
        """填满 period 后 is_ready=True。"""
        ch = HighLowChannel(3)
        ch.update_bar(10.0, 9.0)
        ch.update_bar(11.0, 9.5)
        ch.update_bar(12.0, 10.0)
        assert ch.is_ready


class TestHighLowChannelValues:
    def test_highest_and_lowest(self) -> None:
        """验证最高价和最低价。"""
        ch = HighLowChannel(3)
        ch.update_bar(10.0, 9.0)
        ch.update_bar(15.0, 8.0)
        ch.update_bar(12.0, 10.0)
        assert ch.highest == 15.0
        assert ch.lowest == 8.0

    def test_sliding_window_drops_old(self) -> None:
        """验证滑动窗口丢弃旧值。"""
        ch = HighLowChannel(3)
        ch.update_bar(10.0, 9.0)  # 被踢掉
        ch.update_bar(15.0, 8.0)
        ch.update_bar(12.0, 10.0)
        ch.update_bar(11.0, 9.5)  # 踢掉第一根
        # 窗口: (15,8), (12,10), (11,9.5)
        assert ch.highest == 15.0
        assert ch.lowest == 8.0

    def test_all_same_price(self) -> None:
        """所有价格相同。"""
        ch = HighLowChannel(3)
        ch.update_bar(10.0, 10.0)
        ch.update_bar(10.0, 10.0)
        ch.update_bar(10.0, 10.0)
        assert ch.highest == 10.0
        assert ch.lowest == 10.0

    def test_value_equals_highest(self) -> None:
        """value 属性等于 highest。"""
        ch = HighLowChannel(3)
        ch.update_bar(10.0, 9.0)
        ch.update_bar(15.0, 8.0)
        ch.update_bar(12.0, 10.0)
        assert ch.value == ch.highest == 15.0
