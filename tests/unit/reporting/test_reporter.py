"""T6.1.1: Reporter + CsvReporter 单元测试。"""

from __future__ import annotations

import csv
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from qs.backtest.types import BacktestConfig, BacktestResult
from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.trade import Trade
from qs.reporting.reporter import CsvReporter, Reporter

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("510300")


def _make_result() -> BacktestResult:
    config = BacktestConfig(
        symbol=_SYMBOL,
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 31),
    )
    pf = Portfolio.create(initial_cash=100000.0)
    pf.apply_trade(
        Trade(
            order_id=1,
            timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
            symbol=_SYMBOL,
            side="buy",
            price=10.0,
            quantity=100,
            commission=3.0,
            stamp_duty=0.0,
        )
    )
    pf.update_market_price(_SYMBOL, 10.5)
    pf.snapshot(datetime(2024, 1, 2, tzinfo=_SHANGHAI))
    return BacktestResult(config=config, portfolio=pf, bars_processed=1)


class TestReporterABC:
    def test_cannot_instantiate(self) -> None:
        """TS-1: Reporter 是 ABC。"""
        with pytest.raises(TypeError):
            Reporter()  # type: ignore[abstract]


class TestCsvReporter:
    def test_trades_csv(self, tmp_path: Path) -> None:
        """TS-2: trades.csv 字段完整。"""
        result = _make_result()
        reporter = CsvReporter()
        reporter.generate(result, tmp_path)

        trades_path = tmp_path / "trades.csv"
        assert trades_path.exists()
        with open(trades_path, encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader)
            assert "order_id" in header
            assert "symbol" in header
            assert "side" in header
            rows = list(reader)
            assert len(rows) == 1
            assert rows[0][3] == "buy"

    def test_equity_csv(self, tmp_path: Path) -> None:
        """TS-3: equity.csv 字段完整。"""
        result = _make_result()
        reporter = CsvReporter()
        reporter.generate(result, tmp_path)

        equity_path = tmp_path / "equity.csv"
        assert equity_path.exists()
        with open(equity_path, encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader)
            assert "total_equity" in header
            assert "cash" in header
            rows = list(reader)
            assert len(rows) == 1

    def test_utf8_bom(self, tmp_path: Path) -> None:
        """TS-4: UTF-8 BOM 编码。"""
        result = _make_result()
        reporter = CsvReporter()
        reporter.generate(result, tmp_path)

        for name in ("trades.csv", "equity.csv"):
            raw = (tmp_path / name).read_bytes()
            assert raw[:3] == b"\xef\xbb\xbf"

    def test_empty_data(self, tmp_path: Path) -> None:
        """TS-5: 空交易/空权益曲线不报错。"""
        config = BacktestConfig(
            symbol=_SYMBOL,
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 31),
        )
        pf = Portfolio.create(initial_cash=100000.0)
        result = BacktestResult(config=config, portfolio=pf, bars_processed=0)
        reporter = CsvReporter()
        output = reporter.generate(result, tmp_path)
        assert output == tmp_path
        assert (tmp_path / "trades.csv").exists()
        assert (tmp_path / "equity.csv").exists()
