"""技术因子（RSI / 布林位置 / ROC）。

从 strategy/indicators 的增量式指标转译为批量式因子。

依赖约束：仅依赖 qs.factor.base + pandas/numpy。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from qs.factor.base import Factor, FactorResult

__all__ = ["RSIFactor", "BollingerPositionFactor", "ROCFactor"]


class RSIFactor(Factor):
    """RSI 因子（相对强弱指数）。

    值域 [0, 100]。> 70 超买，< 30 超卖。

    Args:
        period: RSI 窗口（默认 14 日）。
    """

    def __init__(self, period: int = 14) -> None:
        if period < 2:
            raise ValueError(f"period 必须 >= 2，收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"rsi_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        delta = df["close"].diff()
        gain = delta.clip(lower=0)
        loss = (-delta).clip(lower=0)

        avg_gain = gain.ewm(alpha=1 / self._period, min_periods=self._period).mean()
        avg_loss = loss.ewm(alpha=1 / self._period, min_periods=self._period).mean()

        rs = avg_gain / avg_loss.replace(0, np.nan)
        rsi = 100 - 100 / (1 + rs)
        return FactorResult(name=self.name, values=rsi)


class BollingerPositionFactor(Factor):
    """布林带位置因子。

    (close - lower) / (upper - lower)，值域理论上 [0, 1]。
    > 1 在上轨之上，< 0 在下轨之下。

    Args:
        period: 移动平均窗口（默认 20 日）。
        num_std: 标准差倍数（默认 2）。
    """

    def __init__(self, period: int = 20, num_std: float = 2.0) -> None:
        if period < 2:
            raise ValueError(f"period 必须 >= 2，收到 {period}")
        self._period = period
        self._num_std = num_std

    @property
    def name(self) -> str:
        return f"boll_pos_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        ma = df["close"].rolling(self._period).mean()
        std = df["close"].rolling(self._period).std()
        upper = ma + self._num_std * std
        lower = ma - self._num_std * std
        pos = (df["close"] - lower) / (upper - lower)
        return FactorResult(name=self.name, values=pos)


class ROCFactor(Factor):
    """变动速率因子（Rate of Change）。

    ROC = (close - close_N) / close_N × 100（百分比形式）。

    Args:
        period: 回看窗口（默认 12 日）。
    """

    def __init__(self, period: int = 12) -> None:
        if period < 1:
            raise ValueError(f"period 必须 >= 1，收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"roc_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        prev = df["close"].shift(self._period)
        roc = (df["close"] - prev) / prev * 100
        return FactorResult(name=self.name, values=roc)
