"""量价因子测试。"""

from __future__ import annotations

import pandas as pd
import pytest

from qs.factor.builtin.volume_price import (
    TurnoverProxyFactor,
    VolumePriceDivergenceFactor,
    VolumeRatioFactor,
)


@pytest.fixture()
def vp_df() -> pd.DataFrame:
    n = 25
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=n).strftime("%Y-%m-%d"),
            "open": [10.0] * n,
            "high": [10.5] * n,
            "low": [9.5] * n,
            "close": [10.0 + i * 0.1 for i in range(n)],
            "volume": [100000.0 + i * 10000 for i in range(n)],
        }
    )


class TestVolumeRatioFactor:
    def test_name(self) -> None:
        f = VolumeRatioFactor(period=20)
        assert f.name == "volume_ratio_20d"

    def test_invalid_period(self) -> None:
        with pytest.raises(ValueError):
            VolumeRatioFactor(period=0)

    def test_compute(self, vp_df: pd.DataFrame) -> None:
        f = VolumeRatioFactor(period=5)
        result = f.compute(vp_df)
        valid = result.values.dropna()
        # 递增成交量 → 量比 > 1
        assert (valid > 1).all()


class TestTurnoverProxyFactor:
    def test_name(self) -> None:
        f = TurnoverProxyFactor(period=20)
        assert f.name == "turnover_proxy_20d"

    def test_compute(self, vp_df: pd.DataFrame) -> None:
        f = TurnoverProxyFactor(period=5)
        result = f.compute(vp_df)
        valid = result.values.dropna()
        assert (valid > 0).all()


class TestVolumePriceDivergenceFactor:
    def test_name(self) -> None:
        f = VolumePriceDivergenceFactor(period=10)
        assert f.name == "vol_price_divergence_10d"

    def test_compute(self, vp_df: pd.DataFrame) -> None:
        f = VolumePriceDivergenceFactor(period=5)
        result = f.compute(vp_df)
        # 应该有值
        valid = result.values.dropna()
        assert len(valid) > 0

    def test_divergence_sign(self) -> None:
        """价涨量缩 → 正值（看跌信号）。"""
        df = pd.DataFrame(
            {
                "date": pd.date_range("2024-01-02", periods=15).strftime("%Y-%m-%d"),
                "open": [10.0] * 15,
                "high": [10.5] * 15,
                "low": [9.5] * 15,
                "close": [10.0 + i for i in range(15)],  # 价格持续上涨
                "volume": [100000.0 - i * 1000 for i in range(15)],  # 成交量持续萎缩
            }
        )
        f = VolumePriceDivergenceFactor(period=5)
        result = f.compute(df)
        valid = result.values.dropna()
        # 价涨量缩 → 正值
        assert (valid > 0).all()
