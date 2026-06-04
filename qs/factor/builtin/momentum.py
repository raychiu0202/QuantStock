"""动量因子（1M / 3M / 6M）。

计算过去 N 个交易日的收益率。A 股常见动量指标：
- 1M momentum ≈ 20 日收益率
- 3M momentum ≈ 60 日收益率
- 6M momentum ≈ 120 日收益率

依赖约束：仅依赖 qs.factor.base + pandas/numpy。
"""

from __future__ import annotations

import pandas as pd

from qs.factor.base import Factor, FactorResult

__all__ = ["MomentumFactor"]


class MomentumFactor(Factor):
    """动量因子（N 日收益率）。

    Args:
        period: 回看窗口（交易日数）。
                默认 20（1 个月）、60（3 个月）、120（6 个月）。
    """

    def __init__(self, period: int = 20) -> None:
        if period < 1:
            raise ValueError(f"period 必须 >= 1，收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"momentum_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        ret = df["close"].pct_change(self._period)
        return FactorResult(name=self.name, values=ret)


# 预定义快捷实例
Momentum1M: type[MomentumFactor] = MomentumFactor
Momentum3M: type[MomentumFactor] = MomentumFactor
Momentum6M: type[MomentumFactor] = MomentumFactor
