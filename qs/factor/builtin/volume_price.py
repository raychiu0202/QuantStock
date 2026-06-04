"""量价因子（量比 / 换手率代理 / 量价背离）。

A 股特色：量价关系是最常用的短线指标。
- 量比：当日成交量 / 过去 N 日平均成交量
- 换手率代理：成交量 / 流通市值（无流通市值时用总市值代理，或简化为 volume / close）
- 量价背离：价格涨但成交量缩 → 趋势可能反转

依赖约束：仅依赖 qs.factor.base + pandas/numpy。
"""

from __future__ import annotations

import pandas as pd

from qs.factor.base import Factor, FactorResult

__all__ = ["VolumeRatioFactor", "TurnoverProxyFactor", "VolumePriceDivergenceFactor"]


class VolumeRatioFactor(Factor):
    """量比因子 = 当日 volume / MA(volume, N)。

    值 > 1 说明放量，< 1 说明缩量。

    Args:
        period: 均量窗口（默认 20 日）。
    """

    def __init__(self, period: int = 20) -> None:
        if period < 1:
            raise ValueError(f"period 必须 >= 1，收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"volume_ratio_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        avg_vol = df["volume"].rolling(self._period).mean()
        ratio = df["volume"] / avg_vol
        return FactorResult(name=self.name, values=ratio)


class TurnoverProxyFactor(Factor):
    """换手率代理因子 = volume / close（归一化）。

    真实换手率需要流通股本数据，此处用 volume/close 做近似。
    值越大说明交易越活跃。

    Args:
        period: 窗口（默认 20 日，取均值平滑）。
    """

    def __init__(self, period: int = 20) -> None:
        if period < 1:
            raise ValueError(f"period 必须 >= 1，收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"turnover_proxy_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        raw = df["volume"] / df["close"]
        smoothed = raw.rolling(self._period).mean()
        return FactorResult(name=self.name, values=smoothed)


class VolumePriceDivergenceFactor(Factor):
    """量价背离因子。

    正值 = 价涨量缩（看跌信号）；负值 = 价跌量增（看涨信号）。
    计算方式：价格 N 日变化率 - 成交量 N 日变化率。

    Args:
        period: 回看窗口（默认 10 日）。
    """

    def __init__(self, period: int = 10) -> None:
        if period < 1:
            raise ValueError(f"period 必须 >= 1，收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"vol_price_divergence_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        price_chg = df["close"].pct_change(self._period)
        vol_chg = df["volume"].pct_change(self._period)
        divergence = price_chg - vol_chg
        return FactorResult(name=self.name, values=divergence)
