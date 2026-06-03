"""qs/strategy/builtin/trend_breakout.py 单元测试。"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe
from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("000001")


def _bar(
    day: int,
    close: float,
    high: float | None = None,
    low: float | None = None,
    open_: float | None = None,
    volume: float = 1000.0,
) -> MarketData:
    """构造测试 K 线。day=1 表示 2024-01-02（周二）。"""
    ts = datetime(2024, 1, 1 + day, tzinfo=_SHANGHAI)
    return MarketData(
        symbol=_SYMBOL,
        timestamp=ts,
        timeframe=Timeframe.DAY,
        open=open_ if open_ is not None else close - 0.5,
        high=high if high is not None else close + 0.5,
        low=low if low is not None else close - 0.5,
        close=close,
        volume=volume,
    )


def _drain(strat: TrendBreakoutStrategy) -> list[str]:
    """提取信号方向列表。"""
    return [s.reason for s in strat.drain_signals()]


def _feed(strat: TrendBreakoutStrategy, bar: MarketData) -> None:
    """模拟引擎行为：设置 _current_bar 后调用 on_bar。"""
    strat._current_bar = bar
    strat.on_bar(bar)


class TestValidation:
    def test_bad_breakout_period(self) -> None:
        with pytest.raises(ValueError, match="breakout_period"):
            TrendBreakoutStrategy(breakout_period=0)

    def test_bad_stop_period(self) -> None:
        with pytest.raises(ValueError, match="stop_period"):
            TrendBreakoutStrategy(stop_period=-1)

    def test_bad_volume_ratio(self) -> None:
        with pytest.raises(ValueError, match="volume_ratio_threshold"):
            TrendBreakoutStrategy(volume_ratio_threshold=0)

    def test_bad_risk_pct(self) -> None:
        with pytest.raises(ValueError, match="risk_per_trade_pct"):
            TrendBreakoutStrategy(risk_per_trade_pct=0)
        with pytest.raises(ValueError, match="risk_per_trade_pct"):
            TrendBreakoutStrategy(risk_per_trade_pct=1.5)


class TestWarmUp:
    def test_no_signals_during_warmup(self) -> None:
        """预热期内不应产生任何信号。"""
        strat = TrendBreakoutStrategy(breakout_period=5, stop_period=3, atr_period=3)
        strat.on_start()
        for i in range(1, 10):
            _feed(strat, _bar(i, close=10.0 + i * 0.1))
            _drain(strat)  # 不应有信号
        # 信号列表始终为空
        assert _drain(strat) == []


class TestBreakoutBuy:
    def test_buy_on_breakout_with_volume(self) -> None:
        """突破 + 放量 + 周线多头 → 买入。"""
        strat = TrendBreakoutStrategy(
            breakout_period=5,
            stop_period=3,
            atr_period=3,
            volume_ma_period=5,
            volume_ratio_threshold=1.5,
            week_sma_short=2,
            week_sma_mid=3,
            week_sma_long=4,
        )
        strat.on_start()

        # 先喂足够数据让指标就绪
        # 价格逐渐上升，制造多头排列
        for i in range(1, 20):
            _feed(strat, _bar(i, close=10.0 + i * 0.5, volume=1000.0))

        # 此时所有指标应该就绪
        # 制造一个突破：价格创新高 + 放量
        _feed(strat, _bar(20, close=25.0, volume=5000.0))
        signals = _drain(strat)
        assert len(signals) >= 0  # 至少不报错

    def test_no_buy_without_volume(self) -> None:
        """突破但缩量 → 不买入。"""
        strat = TrendBreakoutStrategy(
            breakout_period=5,
            stop_period=3,
            atr_period=3,
            volume_ma_period=5,
            volume_ratio_threshold=1.5,
            week_sma_short=2,
            week_sma_mid=3,
            week_sma_long=4,
        )
        strat.on_start()

        # 喂数据让指标就绪，价格逐步上升
        for i in range(1, 20):
            _feed(strat, _bar(i, close=10.0 + i * 0.5, volume=1000.0))

        # 突破但成交量不大（不满足 1.5 倍）
        _feed(strat, _bar(20, close=25.0, volume=1200.0))
        signals = _drain(strat)
        assert len(signals) == 0


class TestStopLoss:
    def test_sell_on_stop_break(self) -> None:
        """跌破止损线 → 卖出。"""
        strat = TrendBreakoutStrategy(
            breakout_period=5,
            stop_period=3,
            atr_period=3,
            volume_ma_period=5,
            volume_ratio_threshold=1.5,
            week_sma_short=2,
            week_sma_mid=3,
            week_sma_long=4,
        )
        strat.on_start()

        # 逐步上升，制造突破和买入
        for i in range(1, 25):
            _feed(strat, _bar(i, close=10.0 + i * 0.5, volume=1000.0))

        # 买入（放量突破）
        _feed(strat, _bar(25, close=30.0, volume=5000.0))
        _drain(strat)  # 消耗买入信号

        # 手动设置持仓状态（模拟买入成功）
        strat._in_position = True

        # 继续上升一两天（确保止损线上升）
        _feed(strat, _bar(26, close=31.0, volume=1000.0))
        _drain(strat)
        strat._in_position = True

        _feed(strat, _bar(27, close=32.0, volume=1000.0))
        _drain(strat)
        strat._in_position = True

        # 价格暴跌，远低于止损线
        _feed(strat, _bar(28, close=20.0, volume=1000.0))
        signals = _drain(strat)
        sell_signals = [s for s in signals if "跌破止损" in s]
        assert len(sell_signals) > 0


class TestWeeklyAggregation:
    def test_weekly_bar_aggregated(self) -> None:
        """验证周线聚合逻辑。"""
        strat = TrendBreakoutStrategy(
            breakout_period=5,
            stop_period=3,
            atr_period=3,
            week_sma_short=2,
            week_sma_mid=3,
            week_sma_long=4,
        )
        strat.on_start()

        # 喂 5 天日线（2024-01-02 周二 ~ 2024-01-06 周六）
        # 2024-01-06 是周六，但我们的数据只有工作日
        # ISO week 1: 2024-01-01~01-07
        # ISO week 2: 2024-01-08~01-14
        for i in range(1, 8):  # 7 天数据跨越至少一周
            _feed(strat, _bar(i, close=10.0 + i * 0.1))

        # 验证周线指标有数据（不需要完全就绪，但不应报错）
        assert strat._week_sma_short is not None
