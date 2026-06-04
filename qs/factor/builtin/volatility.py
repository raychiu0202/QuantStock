"""波动率因子（历史波动率 / ATR 比）。

- 历史波动率：过去 N 日收益率的标准差
- ATR 比：ATR / 收盘价（波动率的价格无关度量）

依赖约束：仅依赖 qs.factor.base + pandas/numpy。
"""

from __future__ import annotations

import pandas as pd

from qs.factor.base import Factor, FactorResult

__all__ = ["HistVolatilityFactor", "ATRRatioFactor"]


class HistVolatilityFactor(Factor):
    """历史波动率因子（N 日收益率标准差）。

    Args:
        period: 回看窗口（默认 20 日）。
    """

    def __init__(self, period: int = 20) -> None:
        if period < 2:
            raise ValueError(f"period 必须 >= 2（标准差需要至少 2 个样本），收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"hist_volatility_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        ret = df["close"].pct_change()
        vol = ret.rolling(self._period).std()
        return FactorResult(name=self.name, values=vol)


class ATRRatioFactor(Factor):
    """ATR 比因子 = ATR(N) / close。

    衡量"价格波动占价格的比例"，消除绝对价格差异。

    Args:
        period: ATR 窗口（默认 14 日）。
    """

    def __init__(self, period: int = 14) -> None:
        if period < 1:
            raise ValueError(f"period 必须 >= 1，收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"atr_ratio_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        high = df["high"]
        low = df["low"]
        close = df["close"]
        prev_close = close.shift(1)

        tr = pd.concat(
            [high - low, (high - prev_close).abs(), (low - prev_close).abs()],
            axis=1,
        ).max(axis=1)
        atr = tr.rolling(self._period).mean()
        ratio = atr / close
        return FactorResult(name=self.name, values=ratio)
