"""T7.1.1: run_backtest() 一站式函数单元测试。"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from qs.backtest.types import BacktestConfig
from qs.commons.types import Symbol
from qs.execution.runner import run_backtest
from qs.market.types import MarketData, Timeframe
from qs.reporting.reporter import CsvReporter
from qs.strategy.base import Strategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("510300")


def _bar(close: float, day: int) -> MarketData:
    return MarketData(
        symbol=_SYMBOL,
        timestamp=datetime(2024, 1, day, tzinfo=_SHANGHAI),
        timeframe=Timeframe.DAY,
        open=close - 0.1,
        high=close + 0.2,
        low=close - 0.2,
        close=close,
        volume=100000.0,
    )


class _FakeFeed:
    def __init__(self, bars: list[MarketData]) -> None:
        self._bars = bars

    def __iter__(self):
        return iter(self._bars)


class _BuyFirst(Strategy):
    def __init__(self) -> None:
        super().__init__()
        self._bought = False

    def on_bar(self, bar: MarketData) -> None:
        if not self._bought:
            self.buy("first bar", quantity=100)
            self._bought = True


def _config() -> BacktestConfig:
    return BacktestConfig(
        symbol=_SYMBOL,
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 31),
    )


class TestRunBacktest:
    def test_returns_result(self) -> None:
        """TS-1: 返回 BacktestResult。"""
        bars = [_bar(10.0 + i * 0.1, i + 1) for i in range(5)]
        result = run_backtest(
            config=_config(),
            strategy=_BuyFirst(),
            data_feed=_FakeFeed(bars),
        )
        assert result is not None
        assert result.bars_processed > 0

    def test_no_reporter_ok(self) -> None:
        """TS-2: 不传 reporter 时不报错。"""
        bars = [_bar(10.0, 1)]
        result = run_backtest(
            config=_config(),
            strategy=_BuyFirst(),
            data_feed=_FakeFeed(bars),
        )
        assert result.bars_processed == 1

    def test_with_reporter(self, tmp_path: Path) -> None:
        """TS-3: 传 reporter 时生成报告。"""
        bars = [_bar(10.0 + i * 0.1, i + 1) for i in range(5)]
        run_backtest(
            config=_config(),
            strategy=_BuyFirst(),
            data_feed=_FakeFeed(bars),
            reporter=CsvReporter(),
            output_dir=tmp_path / "report",
        )
        assert (tmp_path / "report" / "trades.csv").exists()

    def test_bars_processed(self) -> None:
        """TS-4: bars_processed > 0。"""
        bars = [_bar(10.0 + i * 0.1, i + 1) for i in range(3)]
        result = run_backtest(
            config=_config(),
            strategy=_BuyFirst(),
            data_feed=_FakeFeed(bars),
        )
        assert result.bars_processed == 3
