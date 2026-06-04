"""基本面代理因子测试。"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from qs.factor.builtin.fundamental_proxy import LiquidityFactor, PriceLevelFactor


@pytest.fixture()
def fund_df() -> pd.DataFrame:
    n = 130
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=n).strftime("%Y-%m-%d"),
            "open": [10.0] * n,
            "high": [10.5] * n,
            "low": [9.5] * n,
            "close": [10.0 + i * 0.01 for i in range(n)],
            "volume": [100000.0 + i * 1000 for i in range(n)],
            "amount": [1000000.0 + i * 10000 for i in range(n)],
        }
    )


class TestLiquidityFactor:
    def test_name(self) -> None:
        f = LiquidityFactor(period=20)
        assert f.name == "liquidity_20d"

    def test_compute_with_amount(self, fund_df: pd.DataFrame) -> None:
        f = LiquidityFactor(period=5)
        result = f.compute(fund_df)
        valid = result.values.dropna()
        assert (valid > 0).all()

    def test_compute_without_amount(self) -> None:
        """无 amount 列时 fallback 到 volume × close。"""
        n = 25
        df = pd.DataFrame(
            {
                "date": pd.date_range("2024-01-02", periods=n).strftime("%Y-%m-%d"),
                "open": [10.0] * n,
                "high": [10.5] * n,
                "low": [9.5] * n,
                "close": [10.0] * n,
                "volume": [100000.0] * n,
            }
        )
        f = LiquidityFactor(period=5)
        result = f.compute(df)
        valid = result.values.dropna()
        # volume * close = 100000 * 10 = 1000000
        assert np.allclose(valid.values, 1000000.0)


class TestPriceLevelFactor:
    def test_name(self) -> None:
        f = PriceLevelFactor(period=120)
        assert f.name == "price_level_120d"

    def test_range(self, fund_df: pd.DataFrame) -> None:
        f = PriceLevelFactor(period=20)
        result = f.compute(fund_df)
        valid = result.values.dropna()
        # 百分位值域 (0, 1]
        assert (valid > 0).all()
        assert (valid <= 1).all()

    def test_at_high(self) -> None:
        """最高价时百分位 = 1。"""
        n = 25
        close = list(range(10, 10 + n))
        df = pd.DataFrame(
            {
                "date": pd.date_range("2024-01-02", periods=n).strftime("%Y-%m-%d"),
                "open": close,
                "high": [c + 0.1 for c in close],
                "low": [c - 0.1 for c in close],
                "close": close,
                "volume": [100000.0] * n,
            }
        )
        f = PriceLevelFactor(period=20)
        result = f.compute(df)
        # 最后一行是 20 日窗口内最高价
        assert result.values.iloc[-1] == pytest.approx(1.0)
