"""因子相关性测试。"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from qs.factor.analysis.correlation import FactorCorrelation


@pytest.fixture()
def factor_df() -> pd.DataFrame:
    """包含冗余因子的 DataFrame。"""
    np.random.seed(42)
    n = 100
    a = np.random.randn(n)
    return pd.DataFrame(
        {
            "factor_a": a,
            "factor_b": a * 0.9 + np.random.randn(n) * 0.1,  # 高度相关
            "factor_c": np.random.randn(n),  # 无关
        }
    )


class TestFactorCorrelation:
    def test_threshold_validation(self) -> None:
        with pytest.raises(ValueError, match="threshold"):
            FactorCorrelation(threshold=0)
        with pytest.raises(ValueError, match="threshold"):
            FactorCorrelation(threshold=1.5)

    def test_correlation_matrix(self, factor_df: pd.DataFrame) -> None:
        fc = FactorCorrelation()
        mat = fc.correlation_matrix(factor_df)
        assert mat.shape == (3, 3)
        # 对角线为 1
        for i in range(3):
            assert mat.iloc[i, i] == pytest.approx(1.0)

    def test_find_redundant(self, factor_df: pd.DataFrame) -> None:
        fc = FactorCorrelation(threshold=0.7)
        pairs = fc.find_redundant(factor_df)
        # factor_a 和 factor_b 应该被检测为冗余
        names = {(p.factor_a, p.factor_b) for p in pairs}
        assert ("factor_a", "factor_b") in names or ("factor_b", "factor_a") in names

    def test_no_redundant(self) -> None:
        np.random.seed(42)
        df = pd.DataFrame(
            {
                "a": np.random.randn(100),
                "b": np.random.randn(100),
            }
        )
        fc = FactorCorrelation(threshold=0.7)
        pairs = fc.find_redundant(df)
        assert len(pairs) == 0

    def test_drop_redundant(self, factor_df: pd.DataFrame) -> None:
        fc = FactorCorrelation(threshold=0.7)
        result = fc.drop_redundant(factor_df)
        # 应该去掉至少一个冗余因子
        assert len(result.columns) < len(factor_df.columns)
        assert "factor_c" in result.columns  # 无关因子应保留

    def test_drop_redundant_keep(self, factor_df: pd.DataFrame) -> None:
        fc = FactorCorrelation(threshold=0.7)
        result = fc.drop_redundant(factor_df, keep="factor_b")
        # 保留 factor_b，应去掉 factor_a
        assert "factor_b" in result.columns

    def test_sorted_by_correlation(self, factor_df: pd.DataFrame) -> None:
        fc = FactorCorrelation(threshold=0.01)  # 几乎所有对都会被检测
        pairs = fc.find_redundant(factor_df)
        for i in range(len(pairs) - 1):
            assert abs(pairs[i].correlation) >= abs(pairs[i + 1].correlation)
