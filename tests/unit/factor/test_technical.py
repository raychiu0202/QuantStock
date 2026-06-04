"""技术因子测试。"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from qs.factor.builtin.technical import BollingerPositionFactor, ROCFactor, RSIFactor


@pytest.fixture()
def tech_df() -> pd.DataFrame:
    n = 30
    np.random.seed(42)
    close = 10.0 + np.cumsum(np.random.randn(n) * 0.2)
    close = np.maximum(close, 1.0)
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=n).strftime("%Y-%m-%d"),
            "open": close - 0.05,
            "high": close + 0.15,
            "low": close - 0.15,
            "close": close,
            "volume": [100000.0] * n,
        }
    )


class TestRSIFactor:
    def test_name(self) -> None:
        f = RSIFactor(period=14)
        assert f.name == "rsi_14d"

    def test_invalid_period(self) -> None:
        with pytest.raises(ValueError, match=">= 2"):
            RSIFactor(period=1)

    def test_range(self, tech_df: pd.DataFrame) -> None:
        f = RSIFactor(period=10)
        result = f.compute(tech_df)
        valid = result.values.dropna()
        # RSI 值域 [0, 100]
        assert (valid >= 0).all()
        assert (valid <= 100).all()

    def test_all_up(self) -> None:
        """持续上涨 RSI → 高值。"""
        n = 20
        df = pd.DataFrame(
            {
                "date": pd.date_range("2024-01-02", periods=n).strftime("%Y-%m-%d"),
                "open": range(n),
                "high": range(1, n + 1),
                "low": range(n),
                "close": range(1, n + 1),
                "volume": [100000] * n,
            }
        )
        f = RSIFactor(period=5)
        result = f.compute(df)
        valid = result.values.dropna()
        # 持续上涨 RSI 应该很高
        assert (valid > 70).all()


class TestBollingerPositionFactor:
    def test_name(self) -> None:
        f = BollingerPositionFactor(period=20)
        assert f.name == "boll_pos_20d"

    def test_compute(self, tech_df: pd.DataFrame) -> None:
        f = BollingerPositionFactor(period=10)
        result = f.compute(tech_df)
        valid = result.values.dropna()
        assert len(valid) > 0

    def test_at_upper_band(self) -> None:
        """价格在上轨时 pos > 1。"""
        n = 25
        # 前半段平稳，最后一天突然跳高
        close = [10.0] * 24 + [15.0]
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
        f = BollingerPositionFactor(period=20)
        result = f.compute(df)
        # 最后一天 pos 应该 > 1（在上轨之上）
        assert result.values.iloc[-1] > 1


class TestROCFactor:
    def test_name(self) -> None:
        f = ROCFactor(period=12)
        assert f.name == "roc_12d"

    def test_compute(self) -> None:
        df = pd.DataFrame(
            {
                "date": ["2024-01-02", "2024-01-03", "2024-01-04"],
                "open": [100, 110, 121],
                "high": [101, 111, 122],
                "low": [99, 109, 120],
                "close": [100, 110, 121],
                "volume": [100000, 110000, 120000],
            }
        )
        f = ROCFactor(period=1)
        result = f.compute(df)
        # ROC(1): NaN, 10%, 10%
        assert result.values.isna().iloc[0]
        assert result.values.iloc[1] == pytest.approx(10.0)
        assert result.values.iloc[2] == pytest.approx(10.0)
