"""动量因子测试。"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from qs.factor.builtin.momentum import MomentumFactor


@pytest.fixture()
def price_df() -> pd.DataFrame:
    """30 日线性上涨的价格数据。"""
    n = 30
    close = np.arange(10.0, 10.0 + n)
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=n).strftime("%Y-%m-%d"),
            "open": close - 0.1,
            "high": close + 0.2,
            "low": close - 0.2,
            "close": close,
            "volume": [100000.0] * n,
        }
    )


class TestMomentumFactor:
    def test_name(self) -> None:
        f = MomentumFactor(period=20)
        assert f.name == "momentum_20d"

    def test_invalid_period(self) -> None:
        with pytest.raises(ValueError, match="period"):
            MomentumFactor(period=0)

    def test_compute_basic(self, price_df: pd.DataFrame) -> None:
        f = MomentumFactor(period=5)
        result = f.compute(price_df)
        # 第 5 行有值（pct_change(5) 从第 5 行开始非 NaN）
        assert result.values.iloc[:5].isna().all()
        assert not result.values.iloc[5:].isna().any()

    def test_compute_values(self) -> None:
        df = pd.DataFrame(
            {
                "date": ["2024-01-02", "2024-01-03", "2024-01-04"],
                "open": [10, 11, 12],
                "high": [10.5, 11.5, 12.5],
                "low": [9.5, 10.5, 11.5],
                "close": [10, 11, 12],
                "volume": [100000, 110000, 120000],
            }
        )
        f = MomentumFactor(period=1)
        result = f.compute(df)
        # pct_change(1): [NaN, 0.1, 1/11]
        assert result.values.isna().iloc[0]
        assert result.values.iloc[1] == pytest.approx(0.1)
        assert result.values.iloc[2] == pytest.approx(1 / 11)

    def test_different_periods(self, price_df: pd.DataFrame) -> None:
        f1 = MomentumFactor(period=10)
        f2 = MomentumFactor(period=20)
        r1 = f1.compute(price_df)
        r2 = f2.compute(price_df)
        assert r1.name != r2.name
        # 更长周期前缀 NaN 更多
        assert r1.values.isna().sum() < r2.values.isna().sum()
