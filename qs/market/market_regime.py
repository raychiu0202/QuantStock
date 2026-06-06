"""T7.3.1: MarketRegimeDetector — 大盘择时模块。

用 MA60/MA120 方向判断市场趋势，输出牛市/熊市/震荡。
策略读到"熊市"可以自动降仓或不交易。

判断逻辑：
    1. 计算 MA60/MA120 的斜率（当前值 vs lookback 天前的值）
    2. 两个均线斜率都向上 + 价格 > MA60 → BULLISH
    3. 两个均线斜率都向下 + 价格 < MA60 → BEARISH
    4. 其余 → RANGING

使用方式（增量式，用于回测）::

    detector = MarketRegimeDetector()
    for bar in index_data:
        detector.update(bar.close)
        if detector.is_ready:
            print(detector.regime)

使用方式（批量式，用于 CLI/Web）::

    result = detect_regime(pd.Series([3000, 3010, ...]))

依赖约束（architecture §5）：
    market 可依赖 commons + storage，不依赖其他业务模块。
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum

import pandas as pd

__all__ = [
    "MarketRegime",
    "RegimeConfig",
    "RegimeResult",
    "MarketRegimeDetector",
    "RegimeOverlay",
    "detect_regime",
]


class MarketRegime(Enum):
    """市场状态。"""

    BULLISH = "bullish"  # 牛市：均线多头排列
    BEARISH = "bearish"  # 熊市：均线空头排列
    RANGING = "ranging"  # 震荡：无明确方向


@dataclass(frozen=True)
class RegimeResult:
    """市场状态判断结果。"""

    regime: MarketRegime
    ma60_slope: float  # MA60 斜率（百分比）
    ma120_slope: float  # MA120 斜率（百分比）
    price_vs_ma60: float  # 价格偏离 MA60 的百分比
    price_vs_ma120: float  # 价格偏离 MA120 的百分比


@dataclass(frozen=True)
class RegimeConfig:
    """市场状态检测配置。"""

    short_ma: int = 60  # 短均线周期
    long_ma: int = 120  # 长均线周期
    slope_lookback: int = 20  # 斜率回看天数
    slope_threshold: float = 0.02  # 斜率阈值（2%）


class MarketRegimeDetector:
    """增量式市场状态检测器。

    每次收到新的收盘价，更新内部状态并判断当前市场状态。
    需要至少 long_ma + slope_lookback 个数据点才能就绪。
    """

    def __init__(self, config: RegimeConfig | None = None) -> None:
        self._config = config or RegimeConfig()
        maxlen = self._config.long_ma + self._config.slope_lookback
        self._closes: deque[float] = deque(maxlen=maxlen)
        self._result: RegimeResult | None = None

    def update(self, close: float) -> None:
        """更新收盘价。"""
        self._closes.append(close)
        if len(self._closes) >= self._config.long_ma:
            self._result = self._compute()

    @property
    def is_ready(self) -> bool:
        """是否已收集足够数据。"""
        return self._result is not None

    @property
    def regime(self) -> MarketRegime:
        """当前市场状态。"""
        if self._result is None:
            return MarketRegime.RANGING
        return self._result.regime

    @property
    def result(self) -> RegimeResult | None:
        """完整的判断结果（含诊断信息）。"""
        return self._result

    def _compute(self) -> RegimeResult:
        closes = list(self._closes)
        cfg = self._config

        ma_short = _sma(closes, cfg.short_ma)
        ma_long = _sma(closes, cfg.long_ma)
        short_slope = _slope(closes, cfg.short_ma, cfg.slope_lookback)
        long_slope = _slope(closes, cfg.long_ma, cfg.slope_lookback)

        current = closes[-1]
        price_vs_ma60 = (current - ma_short) / ma_short if ma_short else 0.0
        price_vs_ma120 = (current - ma_long) / ma_long if ma_long else 0.0

        regime = _classify(short_slope, long_slope, price_vs_ma60, cfg.slope_threshold)

        return RegimeResult(
            regime=regime,
            ma60_slope=short_slope,
            ma120_slope=long_slope,
            price_vs_ma60=price_vs_ma60,
            price_vs_ma120=price_vs_ma120,
        )


def _sma(data: list[float], period: int) -> float:
    """计算最后 period 个值的简单移动平均。"""
    return sum(data[-period:]) / period


def _slope(data: list[float], ma_period: int, lookback: int) -> float:
    """计算 MA 的斜率（lookback 天前的 MA vs 当前 MA）。"""
    if len(data) < ma_period + lookback:
        return 0.0
    current_ma = _sma(data, ma_period)
    past_ma = _sma(data[:-lookback], ma_period)
    if past_ma == 0:
        return 0.0
    return (current_ma - past_ma) / past_ma


def _classify(
    short_slope: float,
    long_slope: float,
    price_vs_short: float,
    threshold: float,
) -> MarketRegime:
    """根据指标判断市场状态。"""
    if short_slope > threshold and long_slope > threshold and price_vs_short > 0:
        return MarketRegime.BULLISH
    if short_slope < -threshold and long_slope < -threshold and price_vs_short < 0:
        return MarketRegime.BEARISH
    return MarketRegime.RANGING


def detect_regime(closes: pd.Series, config: RegimeConfig | None = None) -> RegimeResult:
    """批量检测市场状态（用于 CLI/Web）。

    Args:
        closes: 收盘价序列（按时间升序）。
        config: 检测配置。

    Returns:
        RegimeResult，数据不足时返回 RANGING。
    """
    detector = MarketRegimeDetector(config)
    for close in closes:
        detector.update(float(close))
    if detector.result is not None:
        return detector.result
    return RegimeResult(
        regime=MarketRegime.RANGING,
        ma60_slope=0.0,
        ma120_slope=0.0,
        price_vs_ma60=0.0,
        price_vs_ma120=0.0,
    )


class RegimeOverlay:
    """预计算的大盘状态查找表（日期 → 市场状态）。

    在回测前一次性构建，策略通过 regime_at(date) 查询当日市场状态。
    无需修改引擎，策略自行决定如何响应。

    使用方式::

        overlay = RegimeOverlay(index_closes_series)
        strategy._regime_overlay = overlay

        # 策略内部：
        if self.regime == MarketRegime.BEARISH:
            return  # 熊市不交易
    """

    def __init__(
        self,
        index_closes: pd.Series,
        config: RegimeConfig | None = None,
    ) -> None:
        detector = MarketRegimeDetector(config)
        self._regimes: dict[str, MarketRegime] = {}

        for idx, close in zip(index_closes.index, index_closes, strict=False):
            detector.update(float(close))
            if detector.is_ready:
                date_key = str(idx)[:10]
                self._regimes[date_key] = detector.regime

    def regime_at(self, date_str: str) -> MarketRegime:
        """查询指定日期的市场状态。

        Args:
            date_str: 日期字符串（YYYY-MM-DD）。

        Returns:
            MarketRegime，数据不足时返回 RANGING。
        """
        return self._regimes.get(date_str[:10], MarketRegime.RANGING)

    @property
    def latest(self) -> MarketRegime:
        """最新的市场状态。"""
        if self._regimes:
            return list(self._regimes.values())[-1]
        return MarketRegime.RANGING
