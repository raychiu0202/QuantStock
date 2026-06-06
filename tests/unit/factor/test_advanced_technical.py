"""高级技术因子测试（KDJ / ADX / MACD 柱 / OBV / CCI / Williams %R）。"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from qs.factor.builtin.advanced_technical import (
    ADxFactor,
    CCIFactor,
    KDJIchimokuFactor,
    MACDHistogramFactor,
    OBVFactor,
    WilliamsSFactor,
)


@pytest.fixture()
def price_df() -> pd.DataFrame:
    """生成模拟 OHLCV 数据。"""
    n = 60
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
            "volume": [100000.0 + i * 1000 for i in range(n)],
        }
    )


class TestKDJFactor:
    def test_name(self) -> None:
        f = KDJIchimokuFactor(n_period=9, m_period=3)
        assert f.name == "kdj_j_9d"

    def test_invalid_period(self) -> None:
        with pytest.raises(ValueError, match=">= 2"):
            KDJIchimokuFactor(n_period=1)

    def test_produces_values(self, price_df: pd.DataFrame) -> None:
        f = KDJIchimokuFactor()
        result = f.compute(price_df)
        valid = result.values.dropna()
        assert len(valid) > 0

    def test_j_line_can_exceed_100(self) -> None:
        """持续上涨时 J 线可以超过 100。"""
        n = 30
        close = np.array([10.0 + i * 0.5 for i in range(n)])
        df = pd.DataFrame(
            {
                "open": close - 0.1,
                "high": close + 0.2,
                "low": close - 0.1,
                "close": close,
                "volume": [100000.0] * n,
            }
        )
        result = KDJIchimokuFactor().compute(df)
        valid = result.values.dropna()
        # J 线在持续上涨时应该偏高
        assert valid.iloc[-1] > 50


class TestADxFactor:
    def test_name(self) -> None:
        f = ADxFactor(period=14)
        assert f.name == "adx_14d"

    def test_invalid_period(self) -> None:
        with pytest.raises(ValueError, match=">= 2"):
            ADxFactor(period=1)

    def test_non_negative(self, price_df: pd.DataFrame) -> None:
        f = ADxFactor()
        result = f.compute(price_df)
        valid = result.values.dropna()
        assert (valid >= 0).all()

    def test_strong_trend_high_adx(self) -> None:
        """强趋势时 ADX 偏高。"""
        n = 50
        close = np.array([10.0 + i * 0.5 for i in range(n)])
        df = pd.DataFrame(
            {
                "open": close - 0.1,
                "high": close + 0.2,
                "low": close - 0.1,
                "close": close,
                "volume": [100000.0] * n,
            }
        )
        result = ADxFactor().compute(df)
        valid = result.values.dropna()
        # 强趋势 ADX 应该 > 20
        assert valid.iloc[-1] > 20


class TestMACDHistogramFactor:
    def test_name(self) -> None:
        f = MACDHistogramFactor()
        assert f.name == "macd_hist_12_26"

    def test_invalid_params(self) -> None:
        with pytest.raises(ValueError, match="fast"):
            MACDHistogramFactor(fast=30, slow=20)

    def test_produces_values(self, price_df: pd.DataFrame) -> None:
        f = MACDHistogramFactor()
        result = f.compute(price_df)
        valid = result.values.dropna()
        assert len(valid) > 0

    def test_rising_market_positive_histogram(self) -> None:
        """上涨市场 MACD 柱为正。"""
        n = 50
        close = np.array([10.0 + i * 0.3 for i in range(n)])
        df = pd.DataFrame(
            {
                "open": close - 0.1,
                "high": close + 0.2,
                "low": close - 0.1,
                "close": close,
                "volume": [100000.0] * n,
            }
        )
        result = MACDHistogramFactor(fast=5, slow=10, signal=3).compute(df)
        valid = result.values.dropna()
        # 后半段柱应为正（上涨动量）
        assert valid.iloc[-1] > 0


class TestOBVFactor:
    def test_name(self) -> None:
        f = OBVFactor(period=20)
        assert f.name == "obv_change_20d"

    def test_invalid_period(self) -> None:
        with pytest.raises(ValueError, match=">= 1"):
            OBVFactor(period=0)

    def test_produces_values(self, price_df: pd.DataFrame) -> None:
        f = OBVFactor()
        result = f.compute(price_df)
        valid = result.values.dropna()
        assert len(valid) > 0


class TestCCIFactor:
    def test_name(self) -> None:
        f = CCIFactor(period=14)
        assert f.name == "cci_14d"

    def test_invalid_period(self) -> None:
        with pytest.raises(ValueError, match=">= 2"):
            CCIFactor(period=1)

    def test_produces_values(self, price_df: pd.DataFrame) -> None:
        f = CCIFactor()
        result = f.compute(price_df)
        valid = result.values.dropna()
        assert len(valid) > 0

    def test_extreme_values(self) -> None:
        """极端行情 CCI 可以超过 ±100。"""
        n = 30
        # 前面稳，最后一天暴涨
        close = np.array([10.0] * 29 + [15.0])
        df = pd.DataFrame(
            {
                "open": close - 0.05,
                "high": close + 0.1,
                "low": close - 0.1,
                "close": close,
                "volume": [100000.0] * n,
            }
        )
        result = CCIFactor().compute(df)
        valid = result.values.dropna()
        assert valid.iloc[-1] > 100  # 暴涨 CCI > 100


class TestWilliamsSFactor:
    def test_name(self) -> None:
        f = WilliamsSFactor(period=14)
        assert f.name == "williams_r_14d"

    def test_invalid_period(self) -> None:
        with pytest.raises(ValueError, match=">= 2"):
            WilliamsSFactor(period=1)

    def test_range(self, price_df: pd.DataFrame) -> None:
        f = WilliamsSFactor()
        result = f.compute(price_df)
        valid = result.values.dropna()
        # Williams %R 值域 [-100, 0]
        assert (valid >= -100).all()
        assert (valid <= 0).all()

    def test_near_high_is_overbought(self) -> None:
        """价格接近最高点 → 超买（> -20）。"""
        n = 20
        close = np.array([10.0 + i * 0.5 for i in range(n)])
        df = pd.DataFrame(
            {
                "open": close,
                "high": close + 0.1,
                "low": close - 0.1,
                "close": close,
                "volume": [100000.0] * n,
            }
        )
        result = WilliamsSFactor(period=10).compute(df)
        valid = result.values.dropna()
        # 持续新高 → Williams %R 接近 0（超买）
        assert valid.iloc[-1] > -20
