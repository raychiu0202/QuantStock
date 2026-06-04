"""IC 分析器（信息系数 + 信息比率）。

IC (Information Coefficient)：因子值与未来收益率的秩相关系数。
IR (Information Ratio)：IC 均值 / IC 标准差，衡量因子预测稳定性。

因子评级标准：
- A 级：|IC均值| > 0.03 且 IR > 0.5
- B 级：|IC均值| > 0.02 且 IR > 0.3
- C 级：|IC均值| > 0.01
- D 级：其他

依赖约束：仅依赖 qs.factor.base + scipy + pandas/numpy。
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

__all__ = ["ICAnalyzer", "ICSeries", "ICSummary"]


@dataclass(frozen=True)
class ICSeries:
    """IC 序列结果。

    Attributes:
        factor_name: 因子名称。
        ic_values:   每期的 IC 值 Series（索引 = 日期）。
    """

    factor_name: str
    ic_values: pd.Series

    @property
    def mean(self) -> float:
        """IC 均值。"""
        return float(self.ic_values.mean())

    @property
    def std(self) -> float:
        """IC 标准差。"""
        return float(self.ic_values.std())

    @property
    def ir(self) -> float:
        """信息比率 = IC均值 / IC标准差。"""
        s = self.std
        if s == 0:
            return 0.0
        return self.mean / s

    @property
    def win_rate(self) -> float:
        """IC > 0 的比例（预测胜率）。"""
        return float((self.ic_values > 0).mean())

    @property
    def grade(self) -> str:
        """因子评级（A/B/C/D）。"""
        abs_mean = abs(self.mean)
        ir = self.ir
        if abs_mean > 0.03 and ir > 0.5:
            return "A"
        if abs_mean > 0.02 and ir > 0.3:
            return "B"
        if abs_mean > 0.01:
            return "C"
        return "D"


@dataclass(frozen=True)
class ICSummary:
    """IC 分析汇总。"""

    factor_name: str
    ic_mean: float
    ic_std: float
    ir: float
    win_rate: float
    grade: str
    n_periods: int


class ICAnalyzer:
    """IC 分析器。

    计算因子值与未来 N 期收益率的 Spearman 秩相关系数。

    Args:
        forward_period: 前瞻收益率窗口（默认 20 日）。
    """

    def __init__(self, forward_period: int = 20) -> None:
        if forward_period < 1:
            raise ValueError(f"forward_period 必须 >= 1，收到 {forward_period}")
        self._forward_period = forward_period

    @property
    def forward_period(self) -> int:
        return self._forward_period

    def analyze(self, factor_values: pd.Series, prices: pd.Series) -> ICSeries:
        """滚动计算因子 IC 序列。

        将数据按时间窗口分段，每段计算因子值与未来收益率的 Spearman 相关系数。

        Args:
            factor_values: 因子值 Series（索引 = 日期）。
            prices:        收盘价 Series（索引 = 日期）。

        Returns:
            ICSeries 包含每期 IC 值。
        """
        # 计算前瞻收益率
        forward_ret = prices.pct_change(self._forward_period).shift(-self._forward_period)

        # 按月分组计算 IC（每月末截面）
        dates = factor_values.index
        ic_list: list[tuple[object, float]] = []

        # 按月分组
        if isinstance(dates, pd.DatetimeIndex):
            groups = factor_values.groupby(dates.to_period("M"))
        else:
            # 尝试转换为 datetime
            dt_idx = pd.to_datetime(dates)
            groups = factor_values.groupby(dt_idx.to_period("M"))

        for period_end, group_factor in groups:
            if len(group_factor) < 3:
                continue
            # 取对应的收益率
            group_ret = forward_ret.loc[group_factor.index]
            # 去掉 NaN
            mask = group_factor.notna() & group_ret.notna()
            if mask.sum() < 3:
                continue
            f_vals = group_factor[mask].values
            r_vals = group_ret[mask].values
            corr, _ = spearmanr(f_vals, r_vals)
            if np.isnan(corr):
                continue
            ic_list.append((period_end, float(corr)))

        if not ic_list:
            return ICSeries(
                factor_name=getattr(factor_values, "name", "unknown"),
                ic_values=pd.Series(dtype=float),
            )

        idx, vals = zip(*ic_list, strict=True)
        return ICSeries(
            factor_name=getattr(factor_values, "name", "unknown"),
            ic_values=pd.Series(vals, index=list(idx)),
        )

    def analyze_single(
        self,
        factor_values: pd.Series,
        prices: pd.Series,
    ) -> ICSummary:
        """计算单个截面的 IC（全部数据一对）。"""
        forward_ret = prices.pct_change(self._forward_period).shift(-self._forward_period)
        mask = factor_values.notna() & forward_ret.notna()
        if mask.sum() < 3:
            return ICSummary(
                factor_name=getattr(factor_values, "name", "unknown"),
                ic_mean=0.0,
                ic_std=0.0,
                ir=0.0,
                win_rate=0.0,
                grade="D",
                n_periods=0,
            )
        corr, _ = spearmanr(factor_values[mask].values, forward_ret[mask].values)
        ic_mean = float(corr) if not np.isnan(corr) else 0.0
        abs_mean = abs(ic_mean)
        if abs_mean > 0.03:
            grade = "A"
        elif abs_mean > 0.02:
            grade = "B"
        elif abs_mean > 0.01:
            grade = "C"
        else:
            grade = "D"
        return ICSummary(
            factor_name=getattr(factor_values, "name", "unknown"),
            ic_mean=ic_mean,
            ic_std=0.0,
            ir=0.0,
            win_rate=1.0 if ic_mean > 0 else 0.0,
            grade=grade,
            n_periods=int(mask.sum()),
        )
