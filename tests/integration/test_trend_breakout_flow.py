"""集成测试 — 趋势突破策略完整流程。

用内存构造的 K 线数据跑通 TrendBreakoutStrategy → 引擎 → 报告。
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from qs.backtest.types import BacktestResult
from qs.commons.types import Symbol
from qs.execution.runner import BacktestRunner
from qs.market.types import MarketData, Timeframe
from qs.reporting.chinese_reporter import ChineseReporter
from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("000001")


def _bar(close: float, index: int, volume: float = 100000.0) -> MarketData:
    """用 index 从 2024-01-02 开始递增日期。"""
    base = datetime(2024, 1, 2, tzinfo=_SHANGHAI)
    ts = base + timedelta(days=index)
    return MarketData(
        symbol=_SYMBOL,
        timestamp=ts,
        timeframe=Timeframe.DAY,
        open=close - 0.1,
        high=close + 0.3,
        low=close - 0.3,
        close=close,
        volume=volume,
    )


class _InMemoryFeed:
    def __init__(self, bars: list[MarketData]) -> None:
        self._bars = bars

    def __iter__(self):
        return iter(self._bars)


def _generate_trend_bars() -> list[MarketData]:
    """生成含趋势突破形态的 bar 序列。

    - 前 30 根：震荡（10~12），让指标预热
    - 中间 20 根：稳步上升（12~22），制造多头排列和突破
    - 最后 10 根：继续上升（22~25）
    """
    bars: list[MarketData] = []
    idx = 0

    # 阶段 1：震荡（30 根，低量）
    for i in range(30):
        price = 10.0 + (i % 5) * 0.5
        bars.append(_bar(round(price, 2), idx, volume=50000.0))
        idx += 1

    # 阶段 2：稳步上升（20 根，放量突破）
    for i in range(20):
        price = 12.0 + i * 0.5
        vol = 150000.0 if i < 5 else 80000.0  # 前 5 根放量
        bars.append(_bar(round(price, 2), idx, volume=vol))
        idx += 1

    # 阶段 3：继续上升（10 根）
    for i in range(10):
        price = 22.0 + i * 0.3
        bars.append(_bar(round(price, 2), idx, volume=60000.0))
        idx += 1

    return bars


def test_trend_breakout_full_flow(tmp_path: Path) -> None:
    """完整流程：TrendBreakoutStrategy → BacktestRunner → 报告。"""
    bars = _generate_trend_bars()
    feed = _InMemoryFeed(bars)
    output_dir = tmp_path / "report"

    result = (
        BacktestRunner("000001", "2024-01-01", "2024-06-30")
        .strategy(
            TrendBreakoutStrategy(
                breakout_period=10,
                stop_period=5,
                atr_period=5,
                volume_ma_period=10,
                volume_ratio_threshold=1.2,
                week_sma_short=2,
                week_sma_mid=3,
                week_sma_long=4,
            ),
        )
        .cash(100000.0)
        .reporter(ChineseReporter(), output_dir)
        .run(feed)
    )

    # 1. 返回 BacktestResult
    assert isinstance(result, BacktestResult)
    assert result.bars_processed == 60

    # 2. 报告文件生成
    assert (output_dir / "trades.csv").exists()
    assert (output_dir / "equity.csv").exists()
    assert (output_dir / "report.html").exists()

    # 3. 最终权益合理
    assert result.portfolio.current_equity > 0


def test_trend_breakout_no_reporter() -> None:
    """不传 reporter 也能跑通。"""
    bars = _generate_trend_bars()[:40]
    feed = _InMemoryFeed(bars)

    result = (
        BacktestRunner("000001", "2024-01-01", "2024-03-01")
        .strategy(
            TrendBreakoutStrategy(
                breakout_period=5,
                stop_period=3,
                atr_period=3,
                volume_ma_period=5,
                week_sma_short=2,
                week_sma_mid=3,
                week_sma_long=4,
            ),
        )
        .run(feed)
    )
    assert isinstance(result, BacktestResult)
    assert result.bars_processed == 40
    assert result.portfolio.current_equity > 0
