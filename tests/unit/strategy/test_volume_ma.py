"""qs/strategy/indicators/volume_ma.py 单元测试。"""

from __future__ import annotations

from qs.strategy.indicators.volume_ma import VolumeMA


class TestVolumeMAWarmUp:
    def test_not_ready_before_period(self) -> None:
        """预热期内 is_ready=False，value=None。"""
        vma = VolumeMA(3)
        vma.update(100.0)
        assert not vma.is_ready
        assert vma.value is None

    def test_ready_at_period(self) -> None:
        """填满 period 后 is_ready=True。"""
        vma = VolumeMA(3)
        vma.update(100.0)
        vma.update(200.0)
        vma.update(300.0)
        assert vma.is_ready


class TestVolumeMAValues:
    def test_simple_average(self) -> None:
        """验证简单平均。"""
        vma = VolumeMA(3)
        vma.update(100.0)
        vma.update(200.0)
        vma.update(300.0)
        assert abs(vma.value - 200.0) < 1e-6

    def test_sliding_window(self) -> None:
        """验证滑动窗口行为。"""
        vma = VolumeMA(3)
        vma.update(100.0)
        vma.update(200.0)
        vma.update(300.0)
        vma.update(400.0)  # 踢掉 100
        # mean(200, 300, 400) = 300
        assert abs(vma.value - 300.0) < 1e-6

    def test_zero_volume(self) -> None:
        """停牌日成交量为零。"""
        vma = VolumeMA(3)
        vma.update(100.0)
        vma.update(0.0)
        vma.update(200.0)
        # mean(100, 0, 200) = 100
        assert abs(vma.value - 100.0) < 1e-6
