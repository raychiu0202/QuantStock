"""IC 分析器测试。"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from qs.factor.analysis.ic import ICAnalyzer, ICSeries, ICSummary


@pytest.fixture()
def factor_and_price() -> tuple[pd.Series, pd.Series]:
    """构造有预测力的因子数据（因子值 = 未来 20 日收益率 + 噪声）。"""
    np.random.seed(42)
    n = 120
    dates = pd.date_range("2024-01-02", periods=n, freq="B")
    prices = pd.Series(10.0 + np.cumsum(np.random.randn(n) * 0.1), index=dates)
    # 因子 = 未来收益 + 噪声（有正相关）
    forward_ret = prices.pct_change(20).shift(-20)
    noise = np.random.randn(n) * 0.02
    factor = forward_ret + noise
    factor.name = "test_factor"
    return factor, prices


class TestICSeries:
    def test_mean_std(self) -> None:
        ic_vals = pd.Series([0.05, 0.03, 0.04, -0.01, 0.06])
        s = ICSeries(factor_name="f", ic_values=ic_vals)
        assert s.mean == pytest.approx(ic_vals.mean())
        assert s.std > 0

    def test_ir(self) -> None:
        ic_vals = pd.Series([0.1, 0.1, 0.1])
        s = ICSeries(factor_name="f", ic_values=ic_vals)
        assert s.ir > 0

    def test_win_rate(self) -> None:
        ic_vals = pd.Series([0.1, -0.1, 0.2, -0.3, 0.05])
        s = ICSeries(factor_name="f", ic_values=ic_vals)
        assert s.win_rate == pytest.approx(0.6)

    def test_grade_a(self) -> None:
        # 高 IC + 高 IR
        ic_vals = pd.Series([0.05, 0.04, 0.06, 0.05, 0.04, 0.05])
        s = ICSeries(factor_name="f", ic_values=ic_vals)
        assert s.grade == "A"

    def test_grade_d(self) -> None:
        ic_vals = pd.Series([0.001, -0.001, 0.002, -0.002, 0.0])
        s = ICSeries(factor_name="f", ic_values=ic_vals)
        assert s.grade == "D"


class TestICAnalyzer:
    def test_forward_period_validation(self) -> None:
        with pytest.raises(ValueError, match="forward_period"):
            ICAnalyzer(forward_period=0)

    def test_analyze_returns_ic_series(
        self,
        factor_and_price: tuple[pd.Series, pd.Series],
    ) -> None:
        factor, prices = factor_and_price
        analyzer = ICAnalyzer(forward_period=20)
        result = analyzer.analyze(factor, prices)
        assert isinstance(result, ICSeries)
        assert result.factor_name == "test_factor"
        assert len(result.ic_values) > 0

    def test_analyze_single(self) -> None:
        np.random.seed(42)
        n = 50
        factor = pd.Series(np.random.randn(n))
        factor.name = "f"
        prices = pd.Series(10.0 + np.cumsum(np.random.randn(n) * 0.1))
        analyzer = ICAnalyzer(forward_period=5)
        result = analyzer.analyze_single(factor, prices)
        assert isinstance(result, ICSummary)
        assert result.factor_name == "f"
        assert result.n_periods > 0

    def test_insufficient_data(self) -> None:
        factor = pd.Series([1.0, 2.0])
        prices = pd.Series([10.0, 11.0])
        analyzer = ICAnalyzer(forward_period=1)
        result = analyzer.analyze(factor, prices)
        # 数据太少可能无法计算
        assert isinstance(result, ICSeries)
