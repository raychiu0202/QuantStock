"""基本面代理因子（流动性 / 价格水平）。

在没有真实基本面数据时的"穷人的基本面"替代指标：
- 流动性因子：N 日平均成交额（额越大流动性越好）
- 价格水平因子：收盘价百分位（低价股 vs 高价股特征差异）

依赖约束：仅依赖 qs.factor.base + pandas/numpy。
"""

from __future__ import annotations

import pandas as pd

from qs.factor.base import Factor, FactorResult

__all__ = ["LiquidityFactor", "PriceLevelFactor"]


class LiquidityFactor(Factor):
    """流动性因子 = MA(amount, N)。

    使用成交额而非成交量，因为成交额更能反映真实参与资金量。
    amount 列可能缺失（某些数据源不提供），此时 fallback 到 volume × close。

    Args:
        period: 均值窗口（默认 20 日）。
    """

    def __init__(self, period: int = 20) -> None:
        if period < 1:
            raise ValueError(f"period 必须 >= 1，收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"liquidity_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        if "amount" in df.columns and df["amount"].notna().any():
            amount = df["amount"]
        else:
            amount = df["volume"] * df["close"]
        liq = amount.rolling(self._period).mean()
        return FactorResult(name=self.name, values=liq)


class PriceLevelFactor(Factor):
    """价格水平因子 = close 在过去 N 日的百分位排名。

    值域 (0, 1]，1 表示当前价是 N 日最高价。
    用于区分高价股/低价股的不同交易特征。

    Args:
        period: 回看窗口（默认 120 日 ≈ 半年）。
    """

    def __init__(self, period: int = 120) -> None:
        if period < 1:
            raise ValueError(f"period 必须 >= 1，收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"price_level_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        close = df["close"]
        rolling_min = close.rolling(self._period).min()
        rolling_max = close.rolling(self._period).max()
        denom = rolling_max - rolling_min
        # 避免除零（价格不变时）
        pct = (close - rolling_min) / denom.replace(0, pd.NA)
        return FactorResult(name=self.name, values=pct.astype(float))
