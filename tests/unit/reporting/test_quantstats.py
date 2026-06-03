"""T6.1.2: QuantStatsReporter 单元测试。"""

from __future__ import annotations

import warnings
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from qs.backtest.types import BacktestConfig, BacktestResult
from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.trade import Trade
from qs.reporting.quantstats_reporter import QuantStatsReporter

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("510300")


def _make_result_with_equity() -> BacktestResult:
    """构造有 20 条权益快照的结果（QuantStats 需要足够数据点）。"""
    config = BacktestConfig(
        symbol=_SYMBOL,
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 31),
        strategy_name="test strategy",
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
    for day in range(1, 21):
        price = 10.0 + day * 0.2
        pf.update_market_price(_SYMBOL, price)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            pf.snapshot(datetime(2024, 1, day + 1, tzinfo=_SHANGHAI))
    return BacktestResult(config=config, portfolio=pf, bars_processed=20)


class TestQuantStatsReporter:
    def test_returns_output_dir(self, tmp_path: Path) -> None:
        """TS-1: generate 返回 output_dir。"""
        result = _make_result_with_equity()
        reporter = QuantStatsReporter()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            output = reporter.generate(result, tmp_path / "report")
        assert output == tmp_path / "report"

    def test_generates_html(self, tmp_path: Path) -> None:
        """TS-2: 输出 report.html 文件。"""
        result = _make_result_with_equity()
        reporter = QuantStatsReporter()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            reporter.generate(result, tmp_path / "report")
        assert (tmp_path / "report" / "report.html").exists()

    def test_short_equity_no_crash(self, tmp_path: Path) -> None:
        """TS-3: 少于 2 条快照时不崩溃。"""
        config = BacktestConfig(
            symbol=_SYMBOL,
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 31),
        )
        pf = Portfolio.create(initial_cash=100000.0)
        result = BacktestResult(config=config, portfolio=pf, bars_processed=0)
        reporter = QuantStatsReporter()
        reporter.generate(result, tmp_path / "report")
        assert (tmp_path / "report" / "trades.csv").exists()

    def test_also_outputs_csv(self, tmp_path: Path) -> None:
        """TS-4: 同时输出 CSV。"""
        result = _make_result_with_equity()
        reporter = QuantStatsReporter()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            reporter.generate(result, tmp_path / "report")
        assert (tmp_path / "report" / "trades.csv").exists()
        assert (tmp_path / "report" / "equity.csv").exists()
