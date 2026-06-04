"""分层分析器（Quantile Analysis）。

将股票按因子值分为 N 个分位组，比较各组未来收益率的差异。
如果因子有效，高分组和低分组的收益应有显著差异。

依赖约束：仅依赖 qs.factor.base + pandas/numpy。
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

__all__ = ["QuantileAnalyzer", "QuantileResult"]


@dataclass(frozen=True)
class QuantileResult:
    """分层分析结果。

    Attributes:
        factor_name:  因子名称。
        n_quantiles:  分层数。
        returns_by_q: 各分层的平均收益率 dict {q: mean_return}。
        spread:       最高组 - 最低组的收益差（多空收益）。
    """

    factor_name: str
    n_quantiles: int
    returns_by_q: dict[int, float]
    spread: float


class QuantileAnalyzer:
    """分层分析器。

    将股票按因子值分为 N 层，计算各层的平均前瞻收益率。

    Args:
        n_quantiles:     分层数（默认 5）。
        forward_period:  前瞻收益率窗口（默认 20 日）。
    """

    def __init__(self, n_quantiles: int = 5, forward_period: int = 20) -> None:
        if n_quantiles < 2:
            raise ValueError(f"n_quantiles 必须 >= 2，收到 {n_quantiles}")
        if forward_period < 1:
            raise ValueError(f"forward_period 必须 >= 1，收到 {forward_period}")
        self._n_quantiles = n_quantiles
        self._forward_period = forward_period

    @property
    def n_quantiles(self) -> int:
        return self._n_quantiles

    @property
    def forward_period(self) -> int:
        return self._forward_period

    def analyze(self, factor_values: pd.Series, prices: pd.Series) -> QuantileResult:
        """执行分层分析。

        Args:
            factor_values: 因子值 Series。
            prices:        收盘价 Series。

        Returns:
            QuantileResult 包含各分层收益率和多空收益。
        """
        forward_ret = prices.pct_change(self._forward_period).shift(-self._forward_period)

        # 对齐并去掉 NaN
        mask = factor_values.notna() & forward_ret.notna()
        f_clean = factor_values[mask]
        r_clean = forward_ret[mask]

        if len(f_clean) < self._n_quantiles:
            return QuantileResult(
                factor_name=getattr(factor_values, "name", "unknown"),
                n_quantiles=self._n_quantiles,
                returns_by_q={},
                spread=0.0,
            )

        # 按分位数分组
        labels = pd.qcut(f_clean, self._n_quantiles, labels=False, duplicates="drop")

        returns_by_q: dict[int, float] = {}
        for q in range(self._n_quantiles):
            mask_q = labels == q
            if mask_q.sum() == 0:
                returns_by_q[q] = 0.0
            else:
                returns_by_q[q] = float(r_clean[mask_q].mean())

        # 多空收益 = 最高组 - 最低组
        available_qs = sorted(returns_by_q.keys())
        if len(available_qs) >= 2:
            spread = returns_by_q[available_qs[-1]] - returns_by_q[available_qs[0]]
        else:
            spread = 0.0

        return QuantileResult(
            factor_name=getattr(factor_values, "name", "unknown"),
            n_quantiles=self._n_quantiles,
            returns_by_q=returns_by_q,
            spread=spread,
        )

    def analyze_rolling(
        self,
        factor_df: pd.DataFrame,
        price_col: str = "close",
    ) -> pd.DataFrame:
        """滚动分层分析（按月截面）。

        Args:
            factor_df:  DataFrame，包含日期索引 + 因子列 + close 列。
            price_col:  收盘价列名。

        Returns:
            每月各分层收益率的 DataFrame。
        """
        results: list[dict[str, object]] = []
        dates = factor_df.index

        if isinstance(dates, pd.DatetimeIndex):
            groups = factor_df.groupby(dates.to_period("M"))
        else:
            dt_idx = pd.to_datetime(dates)
            groups = factor_df.groupby(dt_idx.to_period("M"))

        for period_end, group in groups:
            if len(group) < self._n_quantiles:
                continue
            row: dict[str, object] = {"period": str(period_end)}
            for col in factor_df.columns:
                if col in (price_col,):
                    continue
                factor_vals = group[col]
                prices = group[price_col]
                result = self.analyze(factor_vals, prices)
                row[col] = result.spread
            results.append(row)

        if not results:
            return pd.DataFrame()
        return pd.DataFrame(results)
