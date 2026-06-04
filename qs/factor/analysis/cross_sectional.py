"""截面因子分析——多股截面 IC + 分层收益 + 因子排名。

CrossSectionalAnalyzer 在每个时间截面上计算因子值与未来收益率的
Spearman 秩相关系数，样本量 = N 只股票（非单股时序点数），
使得 IC/IR 有统计意义。

依赖约束：仅依赖 qs.factor.analysis.ic + scipy + pandas/numpy。
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from qs.factor.analysis.ic import ICSeries, ICSummary

__all__ = ["CrossSectionalAnalyzer", "CrossSectionalResult"]


@dataclass(frozen=True)
class CrossSectionalResult:
    """截面分析结果。

    Attributes:
        factor_name: 因子名称。
        ic_series:   每期截面 IC 值（index=日期）。
        n_periods:   有效截面数。
        n_stocks:    平均每截面股票数。
    """

    factor_name: str
    ic_series: pd.Series
    n_periods: int
    n_stocks: int

    @property
    def ic_mean(self) -> float:
        return float(self.ic_series.mean()) if len(self.ic_series) > 0 else 0.0

    @property
    def ic_std(self) -> float:
        return float(self.ic_series.std()) if len(self.ic_series) > 1 else 0.0

    @property
    def ir(self) -> float:
        s = self.ic_std
        if s == 0:
            return 0.0
        return self.ic_mean / s

    @property
    def win_rate(self) -> float:
        if len(self.ic_series) == 0:
            return 0.0
        return float((self.ic_series > 0).mean())

    @property
    def grade(self) -> str:
        abs_mean = abs(self.ic_mean)
        ir = self.ir
        if abs_mean > 0.03 and ir > 0.5:
            return "A"
        if abs_mean > 0.02 and ir > 0.3:
            return "B"
        if abs_mean > 0.01:
            return "C"
        return "D"

    def to_ic_series(self) -> ICSeries:
        """转换为标准 ICSeries（与单股 IC 分析结果统一格式）。"""
        return ICSeries(
            factor_name=self.factor_name,
            ic_values=self.ic_series,
        )

    def to_summary(self) -> ICSummary:
        """转换为 ICSummary。"""
        return ICSummary(
            factor_name=self.factor_name,
            ic_mean=self.ic_mean,
            ic_std=self.ic_std,
            ir=self.ir,
            win_rate=self.win_rate,
            grade=self.grade,
            n_periods=self.n_periods,
        )


class CrossSectionalAnalyzer:
    """截面 IC 分析器。

    在每个时间截面上，计算 N 只股票的因子值与未来收益率的 Spearman 相关系数。

    Args:
        min_stocks: 每截面最少股票数（默认 10），不足则跳过该截面。
    """

    def __init__(self, min_stocks: int = 10) -> None:
        if min_stocks < 2:
            raise ValueError(f"min_stocks 必须 >= 2，收到 {min_stocks}")
        self._min_stocks = min_stocks

    @property
    def min_stocks(self) -> int:
        return self._min_stocks

    def analyze(
        self,
        panel_df: pd.DataFrame,
        factor_col: str,
        return_col: str = "forward_return",
        date_col: str = "date",
    ) -> CrossSectionalResult:
        """分析单个因子的截面 IC。

        Args:
            panel_df:  Panel DataFrame，含 date/symbol/因子列/return 列。
            factor_col: 因子列名。
            return_col: 前瞻收益率列名。
            date_col:   日期列名。

        Returns:
            CrossSectionalResult。
        """
        required = [date_col, factor_col, return_col]
        for col in required:
            if col not in panel_df.columns:
                return CrossSectionalResult(
                    factor_name=factor_col,
                    ic_series=pd.Series(dtype=float),
                    n_periods=0,
                    n_stocks=0,
                )

        df = panel_df[[date_col, factor_col, return_col]].dropna()
        if df.empty:
            return CrossSectionalResult(
                factor_name=factor_col,
                ic_series=pd.Series(dtype=float),
                n_periods=0,
                n_stocks=0,
            )

        ic_list: list[tuple[object, float]] = []
        total_stocks = 0

        for date_val, group in df.groupby(date_col):
            if len(group) < self._min_stocks:
                continue

            factor_vals = group[factor_col].values
            return_vals = group[return_col].values

            mask = np.isfinite(factor_vals) & np.isfinite(return_vals)
            if mask.sum() < self._min_stocks:
                continue

            corr, _ = spearmanr(factor_vals[mask], return_vals[mask])
            if np.isnan(corr):
                continue

            ic_list.append((date_val, float(corr)))
            total_stocks += int(mask.sum())

        if not ic_list:
            return CrossSectionalResult(
                factor_name=factor_col,
                ic_series=pd.Series(dtype=float),
                n_periods=0,
                n_stocks=0,
            )

        dates, ics = zip(*ic_list, strict=True)
        avg_stocks = total_stocks // len(ic_list) if ic_list else 0

        return CrossSectionalResult(
            factor_name=factor_col,
            ic_series=pd.Series(ics, index=list(dates)),
            n_periods=len(ic_list),
            n_stocks=avg_stocks,
        )

    def analyze_all(
        self,
        panel_df: pd.DataFrame,
        factor_cols: list[str],
        return_col: str = "forward_return",
        date_col: str = "date",
    ) -> list[CrossSectionalResult]:
        """分析多个因子的截面 IC。

        Args:
            panel_df:   Panel DataFrame。
            factor_cols: 因子列名列表。
            return_col: 前瞻收益率列名。
            date_col:   日期列名。

        Returns:
            各因子的 CrossSectionalResult 列表。
        """
        return [self.analyze(panel_df, col, return_col, date_col) for col in factor_cols]

    def quantile_returns(
        self,
        panel_df: pd.DataFrame,
        factor_col: str,
        n_quantiles: int = 5,
        return_col: str = "forward_return",
        date_col: str = "date",
    ) -> pd.DataFrame:
        """按因子值分层计算各层平均收益。

        Args:
            panel_df:   Panel DataFrame。
            factor_col: 因子列名。
            n_quantiles: 分层数（默认 5）。
            return_col: 前瞻收益率列名。
            date_col:   日期列名。

        Returns:
            DataFrame，columns=q1~q5 + spread，index=日期。
        """
        required = [date_col, factor_col, return_col]
        for col in required:
            if col not in panel_df.columns:
                return pd.DataFrame()

        df = panel_df[[date_col, factor_col, return_col]].dropna()
        if df.empty:
            return pd.DataFrame()

        results: list[dict[str, object]] = []

        for date_val, group in df.groupby(date_col):
            if len(group) < n_quantiles:
                continue

            factor_vals = group[factor_col]
            return_vals = group[return_col]

            quantile_labels = pd.qcut(factor_vals, n_quantiles, labels=False, duplicates="drop")

            row: dict[str, object] = {"date": date_val}
            q_means: list[float] = []

            for q in range(n_quantiles):
                mask = quantile_labels == q
                if mask.sum() > 0:
                    mean_ret = float(return_vals[mask].mean())
                    row[f"q{q + 1}"] = mean_ret
                    q_means.append(mean_ret)
                else:
                    row[f"q{q + 1}"] = 0.0
                    q_means.append(0.0)

            # spread = Q5 - Q1（多头 - 空头）
            if len(q_means) >= 2:
                row["spread"] = q_means[-1] - q_means[0]
            else:
                row["spread"] = 0.0

            results.append(row)

        if not results:
            return pd.DataFrame()

        return pd.DataFrame(results)
