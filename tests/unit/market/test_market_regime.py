"""qs/market/market_regime.py 单元测试。"""

from __future__ import annotations

import pandas as pd

from qs.market.market_regime import (
    MarketRegime,
    MarketRegimeDetector,
    RegimeConfig,
    RegimeOverlay,
    RegimeResult,
    detect_regime,
)


def _rising_closes(n: int = 200, start: float = 3000.0, daily_return: float = 0.005) -> list[float]:
    """生成持续上涨的收盘价序列。"""
    closes = [start]
    for _ in range(n - 1):
        closes.append(closes[-1] * (1 + daily_return))
    return closes


def _falling_closes(
    n: int = 200, start: float = 3000.0, daily_return: float = -0.005
) -> list[float]:
    """生成持续下跌的收盘价序列。"""
    closes = [start]
    for _ in range(n - 1):
        closes.append(closes[-1] * (1 + daily_return))
    return closes


def _flat_closes(n: int = 200, base: float = 3000.0, noise: float = 5.0) -> list[float]:
    """生成横盘震荡的收盘价序列（围绕 base 小幅波动）。"""
    import math

    closes = []
    for i in range(n):
        closes.append(base + noise * math.sin(i * 0.3))
    return closes


class TestMarketRegimeDetector:
    def test_rising_trend_is_bullish(self) -> None:
        """TMR-1: 持续上涨 → BULLISH。"""
        detector = MarketRegimeDetector()
        for c in _rising_closes():
            detector.update(c)
        assert detector.is_ready
        assert detector.regime == MarketRegime.BULLISH

    def test_falling_trend_is_bearish(self) -> None:
        """TMR-2: 持续下跌 → BEARISH。"""
        detector = MarketRegimeDetector()
        for c in _falling_closes():
            detector.update(c)
        assert detector.is_ready
        assert detector.regime == MarketRegime.BEARISH

    def test_flat_is_ranging(self) -> None:
        """TMR-3: 横盘震荡 → RANGING。"""
        detector = MarketRegimeDetector()
        for c in _flat_closes():
            detector.update(c)
        assert detector.is_ready
        assert detector.regime == MarketRegime.RANGING

    def test_not_ready_with_insufficient_data(self) -> None:
        """TMR-4: 数据不足时 is_ready=False, regime=RANGING。"""
        detector = MarketRegimeDetector()
        for c in _rising_closes(n=50):  # 只 50 天，不够 MA120
            detector.update(c)
        assert not detector.is_ready
        assert detector.regime == MarketRegime.RANGING

    def test_result_contains_diagnostics(self) -> None:
        """结果包含诊断信息。"""
        detector = MarketRegimeDetector()
        for c in _rising_closes():
            detector.update(c)
        result = detector.result
        assert result is not None
        assert isinstance(result, RegimeResult)
        assert result.ma60_slope > 0
        assert result.ma120_slope > 0
        assert result.price_vs_ma60 > 0

    def test_custom_config(self) -> None:
        """TMR-6: 自定义配置生效。"""
        config = RegimeConfig(short_ma=20, long_ma=40, slope_threshold=0.01)
        detector = MarketRegimeDetector(config)
        # 50 天数据足够 MA40
        for c in _rising_closes(n=80, daily_return=0.01):
            detector.update(c)
        assert detector.is_ready
        assert detector.regime == MarketRegime.BULLISH


class TestDetectRegime:
    def test_batch_rising_is_bullish(self) -> None:
        """TMR-5: 批量接口 — 上涨 → BULLISH。"""
        closes = pd.Series(_rising_closes())
        result = detect_regime(closes)
        assert result.regime == MarketRegime.BULLISH
        assert isinstance(result, RegimeResult)

    def test_batch_falling_is_bearish(self) -> None:
        """批量接口 — 下跌 → BEARISH。"""
        closes = pd.Series(_falling_closes())
        result = detect_regime(closes)
        assert result.regime == MarketRegime.BEARISH

    def test_batch_flat_is_ranging(self) -> None:
        """批量接口 — 横盘 → RANGING。"""
        closes = pd.Series(_flat_closes())
        result = detect_regime(closes)
        assert result.regime == MarketRegime.RANGING

    def test_batch_insufficient_data_returns_ranging(self) -> None:
        """批量接口 — 数据不足 → RANGING（默认值）。"""
        closes = pd.Series(_rising_closes(n=30))
        result = detect_regime(closes)
        assert result.regime == MarketRegime.RANGING
        assert result.ma60_slope == 0.0


class TestRegimeOverlay:
    def test_overlay_returns_correct_regime(self) -> None:
        """RegimeOverlay 预计算后按日期查询。"""
        dates = pd.date_range("2024-01-01", periods=200, freq="B")
        closes = pd.Series(_rising_closes(200), index=dates)
        overlay = RegimeOverlay(closes)

        # 最后一天应该是牛市
        assert overlay.regime_at("2024-09-24") == MarketRegime.BULLISH
        # 早期数据不足时返回 RANGING
        assert overlay.regime_at("2024-01-02") == MarketRegime.RANGING

    def test_overlay_latest(self) -> None:
        """overlay.latest 返回最新状态。"""
        dates = pd.date_range("2024-01-01", periods=200, freq="B")
        closes = pd.Series(_rising_closes(200), index=dates)
        overlay = RegimeOverlay(closes)
        assert overlay.latest == MarketRegime.BULLISH
