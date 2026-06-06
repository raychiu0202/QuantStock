"""高级技术因子（KDJ / ADX / MACD 柱 / OBV / CCI / Williams %R）。

A 股实战中最常用的 6 个技术指标：
- KDJ：随机指标，散户最爱用的超买超卖指标
- ADX：趋势强度，弱趋势不入场
- MACD 柱：趋势确认 + 动量变化
- OBV：能量潮，量价累积指标（"量在价先"）
- CCI：商品通道指标，超买超卖
- Williams %R：威廉指标，与 KDJ 互补

依赖约束：仅依赖 qs.factor.base + pandas/numpy。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from qs.factor.base import Factor, FactorResult

__all__ = [
    "KDJIchimokuFactor",
    "ADxFactor",
    "MACDHistogramFactor",
    "OBVFactor",
    "CCIFactor",
    "WilliamsSFactor",
]


class KDJIchimokuFactor(Factor):
    """KDJ 随机指标因子。

    K = 当前收盘价在 N 日最高最低区间中的位置（快线）
    D = K 的 M 日移动平均（慢线）
    J = 3K - 2D（超买超卖加速线）

    值域：K/D 通常 [0, 100]，J 可超出。
    > 80 超买，< 20 超卖。

    Args:
        n_period: K 计算的回看天数（默认 9）。
        m_period: D 平滑天数（默认 3）。
    """

    def __init__(self, n_period: int = 9, m_period: int = 3) -> None:
        if n_period < 2:
            raise ValueError(f"n_period 必须 >= 2，收到 {n_period}")
        if m_period < 1:
            raise ValueError(f"m_period 必须 >= 1，收到 {m_period}")
        self._n = n_period
        self._m = m_period

    @property
    def name(self) -> str:
        return f"kdj_j_{self._n}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        low_min = df["low"].rolling(self._n).min()
        high_max = df["high"].rolling(self._n).max()
        rng = high_max - low_min
        rsv = (df["close"] - low_min) / rng.replace(0, np.nan) * 100

        k = rsv.ewm(alpha=1 / self._m, min_periods=self._m).mean()
        d = k.ewm(alpha=1 / self._m, min_periods=self._m).mean()
        j = 3 * k - 2 * d
        return FactorResult(name=self.name, values=j)


class ADxFactor(Factor):
    """ADX 趋势强度因子。

    ADX > 25 表示趋势明确（适合趋势策略），
    ADX < 20 表示无趋势（适合均值回归或不交易）。

    Args:
        period: ATR 和 ADX 的平滑周期（默认 14）。
    """

    def __init__(self, period: int = 14) -> None:
        if period < 2:
            raise ValueError(f"period 必须 >= 2，收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"adx_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        high = df["high"]
        low = df["low"]
        close = df["close"]

        # True Range
        tr1 = high - low
        tr2 = (high - close.shift(1)).abs()
        tr3 = (low - close.shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

        # Directional Movement
        up_move = high - high.shift(1)
        down_move = low.shift(1) - low
        plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0)
        minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0)

        atr = (
            pd.Series(tr, index=df.index)
            .ewm(alpha=1 / self._period, min_periods=self._period)
            .mean()
        )

        plus_di = (
            100
            * pd.Series(plus_dm, index=df.index)
            .ewm(alpha=1 / self._period, min_periods=self._period)
            .mean()
            / atr.replace(0, np.nan)
        )
        minus_di = (
            100
            * pd.Series(minus_dm, index=df.index)
            .ewm(alpha=1 / self._period, min_periods=self._period)
            .mean()
            / atr.replace(0, np.nan)
        )

        dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
        adx = dx.ewm(alpha=1 / self._period, min_periods=self._period).mean()

        return FactorResult(name=self.name, values=adx)


class MACDHistogramFactor(Factor):
    """MACD 柱状图因子。

    MACD 柱 = MACD 线 - 信号线。
    正值表示上升动量，负值表示下降动量。
    柱由负转正 = 买入信号，由正转负 = 卖出信号。

    Args:
        fast: 快线 EMA 周期（默认 12）。
        slow: 慢线 EMA 周期（默认 26）。
        signal: 信号线 EMA 周期（默认 9）。
    """

    def __init__(self, fast: int = 12, slow: int = 26, signal: int = 9) -> None:
        if fast >= slow:
            raise ValueError(f"fast({fast}) 必须 < slow({slow})")
        self._fast = fast
        self._slow = slow
        self._signal = signal

    @property
    def name(self) -> str:
        return f"macd_hist_{self._fast}_{self._slow}"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        ema_fast = df["close"].ewm(span=self._fast, min_periods=self._fast).mean()
        ema_slow = df["close"].ewm(span=self._slow, min_periods=self._slow).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=self._signal, min_periods=self._signal).mean()
        hist = macd_line - signal_line
        return FactorResult(name=self.name, values=hist)


class OBVFactor(Factor):
    """OBV 能量潮因子（On-Balance Volume）。

    "量在价先"是 A 股最重要的规律之一。
    OBV 上升 = 买盘力量强，OBV 下降 = 卖盘力量强。
    返回 N 日 OBV 变化率（百分比）。

    Args:
        period: 变化率回看天数（默认 20）。
    """

    def __init__(self, period: int = 20) -> None:
        if period < 1:
            raise ValueError(f"period 必须 >= 1，收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"obv_change_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        direction = np.sign(df["close"].diff())
        obv = (direction * df["volume"]).cumsum()
        obv_change = obv.pct_change(self._period) * 100
        return FactorResult(name=self.name, values=obv_change)


class CCIFactor(Factor):
    """CCI 商品通道指标因子。

    衡量价格偏离统计平均的程度。
    CCI > 100 超买，CCI < -100 超卖。

    Args:
        period: 回看天数（默认 14）。
    """

    def __init__(self, period: int = 14) -> None:
        if period < 2:
            raise ValueError(f"period 必须 >= 2，收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"cci_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        tp = (df["high"] + df["low"] + df["close"]) / 3
        ma = tp.rolling(self._period).mean()
        md = tp.rolling(self._period).apply(lambda x: np.abs(x - x.mean()).mean(), raw=True)
        cci = (tp - ma) / (0.015 * md.replace(0, np.nan))
        return FactorResult(name=self.name, values=cci)


class WilliamsSFactor(Factor):
    """Williams %R 威廉指标因子。

    衡量当前收盘价在 N 日最高最低区间中的位置。
    值域 [-100, 0]。
    > -20 超买，< -80 超卖。

    Args:
        period: 回看天数（默认 14）。
    """

    def __init__(self, period: int = 14) -> None:
        if period < 2:
            raise ValueError(f"period 必须 >= 2，收到 {period}")
        self._period = period

    @property
    def name(self) -> str:
        return f"williams_r_{self._period}d"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        high_max = df["high"].rolling(self._period).max()
        low_min = df["low"].rolling(self._period).min()
        rng = high_max - low_min
        wr = (high_max - df["close"]) / rng.replace(0, np.nan) * -100
        return FactorResult(name=self.name, values=wr)
