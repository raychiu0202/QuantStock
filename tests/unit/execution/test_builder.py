"""T7.1.2: BacktestRunner Builder 单元测试。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from qs.commons.types import Symbol
from qs.execution.runner import BacktestRunner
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


class _DummyStrategy(Strategy):
    def on_bar(self, bar: MarketData) -> None:
        if not hasattr(self, "_bought"):
            self.buy("buy", quantity=100)
            self._bought = True  # type: ignore[attr-defined]


def _make_bars(count: int) -> list[MarketData]:
    return [_bar(10.0 + i * 0.1, i + 1) for i in range(count)]


class TestBacktestRunner:
    def test_chaining(self) -> None:
        """TS-1: 链式调用返回 BacktestResult。"""
        result = (
            BacktestRunner("510300", "2024-01-01", "2024-01-31")
            .strategy(_DummyStrategy())
            .run(_FakeFeed(_make_bars(3)))
        )
        assert result is not None
        assert result.bars_processed == 3

    def test_defaults(self) -> None:
        """TS-2: 默认值正确。"""
        result = (
            BacktestRunner("510300", "2024-01-01", "2024-01-31")
            .strategy(_DummyStrategy())
            .run(_FakeFeed(_make_bars(2)))
        )
        assert result.config.initial_cash == 100000.0
        assert result.config.commission_rate == 0.0003

    def test_custom_params(self) -> None:
        """TS-3: 自定义参数覆盖默认值。"""
        result = (
            BacktestRunner("510300", "2024-01-01", "2024-01-31")
            .strategy(_DummyStrategy())
            .cash(500000)
            .fees(0.001, 0.002)
            .slippage(0.005)
            .run(_FakeFeed(_make_bars(2)))
        )
        assert result.config.initial_cash == 500000
        assert result.config.commission_rate == 0.001
        assert result.config.slippage_rate == 0.005

    def test_no_strategy_raises(self) -> None:
        """不设 strategy 应报错。"""
        runner = BacktestRunner("510300", "2024-01-01", "2024-01-31")
        with pytest.raises(ValueError):
            runner.run(_FakeFeed(_make_bars(1)))

    def test_with_reporter(self, tmp_path: Path) -> None:
        """传 reporter 时生成报告。"""
        result = (
            BacktestRunner("510300", "2024-01-01", "2024-01-31")
            .strategy(_DummyStrategy())
            .reporter(CsvReporter(), tmp_path / "report")
            .run(_FakeFeed(_make_bars(3)))
        )
        assert result.bars_processed == 3
        assert (tmp_path / "report" / "trades.csv").exists()
