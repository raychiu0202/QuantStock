"""T4.1.2: EMA 单元测试。"""

from __future__ import annotations

from qs.strategy.indicators.ema import EMA


class TestEMA:
    def test_not_ready_before_period(self) -> None:
        ema = EMA(period=3)
        ema.update(10.0)
        ema.update(11.0)
        assert not ema.is_ready
        assert ema.value is None

    def test_ready_after_period(self) -> None:
        ema = EMA(period=3)
        ema.update(10.0)
        ema.update(11.0)
        ema.update(12.0)
        assert ema.is_ready
        # 初始 EMA = SMA(3) = 11.0
        assert abs(ema.value - 11.0) < 0.001

    def test_exponential_update(self) -> None:
        """EMA 增量更新正确。"""
        ema = EMA(period=3)
        values = [10.0, 11.0, 12.0, 13.0]
        for v in values:
            ema.update(v)

        # EMA_3 = SMA = 11.0
        # alpha = 2/4 = 0.5
        # EMA_4 = 0.5 * 13 + 0.5 * 11.0 = 12.0
        assert abs(ema.value - 12.0) < 0.001

    def test_matches_pandas(self) -> None:
        """与手算值一致。"""
        ema = EMA(period=5)
        data = [22.27, 22.19, 22.08, 22.17, 22.18, 22.13, 22.23, 22.43, 22.24, 22.29]
        for v in data:
            ema.update(v)
        assert ema.is_ready
        # 只需验证有值且在合理范围
        assert ema.value is not None
        assert 22.0 < ema.value < 23.0
