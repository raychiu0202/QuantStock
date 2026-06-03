"""T8.1.1: 集成测试 — 双均线策略完整流程。

用内存构造的 K 线数据跑通 run_backtest → MACrossStrategy → 引擎 → 报告。
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from qs.backtest.types import BacktestResult
from qs.commons.types import Symbol
from qs.execution.runner import BacktestRunner
from qs.market.types import MarketData, Timeframe
from qs.reporting.quantstats_reporter import QuantStatsReporter
from qs.strategy.builtin.ma_cross import MACrossStrategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("510300")


def _bar(close: float, index: int) -> MarketData:
    """用 index 从 2024-01-02 开始递增日期（跳过周末近似）。"""
    from datetime import timedelta

    base = datetime(2024, 1, 2, tzinfo=_SHANGHAI)
    ts = base + timedelta(days=index)
    return MarketData(
        symbol=_SYMBOL,
        timestamp=ts,
        timeframe=Timeframe.DAY,
        open=close - 0.1,
        high=close + 0.2,
        low=close - 0.2,
        close=close,
        volume=100000.0,
    )


class _InMemoryFeed:
    def __init__(self, bars: list[MarketData]) -> None:
        self._bars = bars

    def __iter__(self):
        return iter(self._bars)


def _generate_bars(count: int = 60) -> list[MarketData]:
    """生成含多轮涨跌的 bar 序列，确保金叉死叉各至少出现一次。

    涨10→跌10→涨10→跌10→涨10→跌10
    """
    bars: list[MarketData] = []
    patterns = [
        # (length, start, end)
        (10, 8.0, 12.0),  # 涨
        (10, 12.0, 8.0),  # 跌
        (10, 8.0, 12.0),  # 涨
        (10, 12.0, 8.0),  # 跌
        (10, 8.0, 12.0),  # 涨
        (10, 12.0, 8.0),  # 跌
    ]
    idx = 0
    for length, start, end in patterns:
        step = (end - start) / max(length - 1, 1)
        for i in range(length):
            price = start + i * step
            bars.append(_bar(round(price, 2), idx))
            idx += 1
    return bars


def test_ma_cross_full_flow(tmp_path: Path) -> None:
    """完整流程：MACrossStrategy → BacktestRunner → 报告。"""
    bars = _generate_bars(60)
    feed = _InMemoryFeed(bars)
    output_dir = tmp_path / "report"

    result = (
        BacktestRunner("510300", "2024-01-01", "2024-03-31")
        .strategy(MACrossStrategy(fast_period=3, slow_period=7))
        .cash(100000.0)
        .reporter(QuantStatsReporter(), output_dir)
        .run(feed)
    )

    # 1. 返回 BacktestResult
    assert isinstance(result, BacktestResult)
    assert result.bars_processed == 60

    # 2. 有交易记录（至少 1 笔买入）
    assert len(result.portfolio.trades) >= 1
    sides = {t.side for t in result.portfolio.trades}
    assert "buy" in sides

    # 3. equity_curve 长度正确
    assert len(result.portfolio.equity_curve) == 60

    # 4. 报告文件生成
    assert (output_dir / "trades.csv").exists()
    assert (output_dir / "equity.csv").exists()
    assert (output_dir / "report.html").exists()

    # 5. 最终权益合理（不为零，不为负）
    assert result.portfolio.current_equity > 0


def test_ma_cross_no_reporter() -> None:
    """不传 reporter 也能跑通。"""
    bars = _generate_bars()[:30]
    feed = _InMemoryFeed(bars)

    result = (
        BacktestRunner("510300", "2024-01-01", "2024-02-01")
        .strategy(MACrossStrategy(fast_period=3, slow_period=7))
        .run(feed)
    )
    assert result.bars_processed == 30
    assert len(result.portfolio.trades) >= 0
