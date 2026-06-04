"""波动率因子测试。"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from qs.factor.builtin.volatility import ATRRatioFactor, HistVolatilityFactor


@pytest.fixture()
def vol_df() -> pd.DataFrame:
    """25 日数据，带波动。"""
    n = 25
    np.random.seed(42)
    close = 10.0 + np.cumsum(np.random.randn(n) * 0.3)
    close = np.maximum(close, 1.0)  # 确保价格为正
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=n).strftime("%Y-%m-%d"),
            "open": close - 0.1,
            "high": close + np.abs(np.random.randn(n) * 0.2),
            "low": close - np.abs(np.random.randn(n) * 0.2),
            "close": close,
            "volume": [100000.0] * n,
        }
    )


class TestHistVolatilityFactor:
    def test_name(self) -> None:
        f = HistVolatilityFactor(period=20)
        assert f.name == "hist_volatility_20d"

    def test_invalid_period(self) -> None:
        with pytest.raises(ValueError, match=">= 2"):
            HistVolatilityFactor(period=1)

    def test_compute(self, vol_df: pd.DataFrame) -> None:
        f = HistVolatilityFactor(period=10)
        result = f.compute(vol_df)
        # 前 10 行应该有 NaN（rolling 窗口不够）
        assert result.values.iloc[:10].isna().any()
        # 后面的值应该是正数（波动率非负）
        valid = result.values.dropna()
        assert (valid >= 0).all()


class TestATRRatioFactor:
    def test_name(self) -> None:
        f = ATRRatioFactor(period=14)
        assert f.name == "atr_ratio_14d"

    def test_compute(self, vol_df: pd.DataFrame) -> None:
        f = ATRRatioFactor(period=5)
        result = f.compute(vol_df)
        # ATR ratio 应该是正数
        valid = result.values.dropna()
        assert (valid >= 0).all()

    def test_flat_prices(self) -> None:
        """价格不变时 ATR ≈ 0。"""
        n = 20
        df = pd.DataFrame(
            {
                "date": pd.date_range("2024-01-02", periods=n).strftime("%Y-%m-%d"),
                "open": [10.0] * n,
                "high": [10.1] * n,
                "low": [9.9] * n,
                "close": [10.0] * n,
                "volume": [100000.0] * n,
            }
        )
        f = ATRRatioFactor(period=5)
        result = f.compute(df)
        valid = result.values.dropna()
        # 固定波动下 ATR 比应该很小但非零
        assert (valid > 0).all()
        assert (valid < 0.1).all()
