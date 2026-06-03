"""BollingerBands 指标单元测试。"""

from qs.strategy.indicators.bollinger_bands import BollingerBands


class TestBollingerBands:
    """BollingerBands 指标测试。"""

    def test_not_ready_before_period(self) -> None:
        bb = BollingerBands(period=5)
        bb.update(10.0)
        assert not bb.is_ready
        assert bb.value is None
        assert bb.upper is None
        assert bb.lower is None

    def test_becomes_ready_after_period(self) -> None:
        bb = BollingerBands(period=3)
        bb.update(10.0)
        bb.update(11.0)
        bb.update(12.0)
        assert bb.is_ready

    def test_middle_is_sma(self) -> None:
        bb = BollingerBands(period=3)
        for v in [10.0, 11.0, 12.0]:
            bb.update(v)
        assert bb.middle == 11.0

    def test_upper_lower_symmetric(self) -> None:
        bb = BollingerBands(period=3, num_std=2.0)
        for v in [10.0, 11.0, 12.0]:
            bb.update(v)
        assert bb.upper is not None
        assert bb.lower is not None
        # upper - middle == middle - lower
        assert abs((bb.upper - 11.0) - (11.0 - bb.lower)) < 1e-10

    def test_bandwidth(self) -> None:
        bb = BollingerBands(period=3, num_std=2.0)
        for v in [10.0, 11.0, 12.0]:
            bb.update(v)
        bw = bb.bandwidth
        assert bw is not None
        assert bw > 0

    def test_constant_input_zero_bandwidth(self) -> None:
        bb = BollingerBands(period=3)
        for _ in range(3):
            bb.update(10.0)
        assert bb.middle == 10.0
        assert bb.upper == 10.0
        assert bb.lower == 10.0
        # stdev = 0 → bandwidth = 0/10 = 0
        assert bb.bandwidth == 0.0

    def test_sliding_window(self) -> None:
        bb = BollingerBands(period=3)
        for v in [10.0, 20.0, 30.0]:
            bb.update(v)
        m1 = bb.middle
        bb.update(40.0)  # 窗口变为 [20, 30, 40]
        m2 = bb.middle
        assert m2 is not None and m1 is not None
        assert m2 == 30.0
        assert m1 == 20.0
