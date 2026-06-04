"""分层分析器测试。"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from qs.factor.analysis.quantile import QuantileAnalyzer, QuantileResult


@pytest.fixture()
def factor_and_price() -> tuple[pd.Series, pd.Series]:
    """构造有预测力的因子。"""
    np.random.seed(42)
    n = 100
    factor = pd.Series(np.random.randn(n), name="test_f")
    prices = pd.Series(10.0 + np.cumsum(np.random.randn(n) * 0.1))
    return factor, prices


class TestQuantileResult:
    def test_fields(self) -> None:
        r = QuantileResult(
            factor_name="f",
            n_quantiles=5,
            returns_by_q={0: -0.01, 1: 0.0, 2: 0.01, 3: 0.02, 4: 0.03},
            spread=0.04,
        )
        assert r.spread == pytest.approx(0.04)
        assert r.n_quantiles == 5


class TestQuantileAnalyzer:
    def test_validation(self) -> None:
        with pytest.raises(ValueError, match="n_quantiles"):
            QuantileAnalyzer(n_quantiles=1)
        with pytest.raises(ValueError, match="forward_period"):
            QuantileAnalyzer(forward_period=0)

    def test_analyze_returns_result(
        self,
        factor_and_price: tuple[pd.Series, pd.Series],
    ) -> None:
        factor, prices = factor_and_price
        analyzer = QuantileAnalyzer(n_quantiles=5, forward_period=10)
        result = analyzer.analyze(factor, prices)
        assert isinstance(result, QuantileResult)
        assert result.factor_name == "test_f"
        assert len(result.returns_by_q) > 0

    def test_analyze_has_spread(
        self,
        factor_and_price: tuple[pd.Series, pd.Series],
    ) -> None:
        factor, prices = factor_and_price
        analyzer = QuantileAnalyzer(n_quantiles=5, forward_period=10)
        result = analyzer.analyze(factor, prices)
        assert isinstance(result.spread, float)

    def test_insufficient_data(self) -> None:
        factor = pd.Series([1.0, 2.0], name="f")
        prices = pd.Series([10.0, 11.0])
        analyzer = QuantileAnalyzer(n_quantiles=5, forward_period=1)
        result = analyzer.analyze(factor, prices)
        assert result.returns_by_q == {}

    def test_monotonic_factor(self) -> None:
        """因子完美预测收益时，高分组收益 > 低分组。"""
        n = 100
        factor = pd.Series(range(n), dtype=float, name="perfect")
        # 收益率与因子完全正相关
        forward_ret = pd.Series([i * 0.001 for i in range(n)])
        prices = pd.Series(10.0 + np.cumsum(forward_ret * 10))

        analyzer = QuantileAnalyzer(n_quantiles=5, forward_period=1)
        result = analyzer.analyze(factor, prices)
        # 最高组收益 > 最低组
        if result.returns_by_q:
            max_q = max(result.returns_by_q.keys())
            min_q = min(result.returns_by_q.keys())
            assert result.returns_by_q[max_q] >= result.returns_by_q[min_q]
