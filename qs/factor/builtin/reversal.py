"""短期反转因子。

过去 N 日收益率的相反数——短期涨太多容易回调。
A 股"涨停→次日冲高回落"现象的量化表达。

依赖约束：仅依赖 qs.factor.base + pandas/numpy。
"""

from __future__ import annotations

import pandas as pd

from qs.factor.base import Factor, FactorResult

__all__ = ["ReversalFactor"]


class ReversalFactor(Factor):
    """短期反转因子 = -1 × 过去 N 日收益率。

    值越大说明前期跌幅越大，反弹概率越高。

    Args:
        period: 回看窗口（默认 5 日）。
    """

    def __init__(self, period: int = 5) -> None:
        if period < 1:
            raise ValueError(f"period 必须 >= 1，收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"reversal_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        ret = -df["close"].pct_change(self._period)
        return FactorResult(name=self.name, values=ret)
