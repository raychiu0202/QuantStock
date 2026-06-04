"""PortfolioReporter 单元测试。"""

from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from qs.backtest.types import BacktestConfig, BacktestResult
from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.trade import Trade
from qs.reporting.portfolio_reporter import PortfolioReporter

_TZ = ZoneInfo("Asia/Shanghai")
_SYM_A = Symbol("600519")
_SYM_B = Symbol("000858")


def _make_result(cash: float = 100000.0) -> BacktestResult:
    pf = Portfolio.create(initial_cash=cash)
    pf.apply_trade(Trade(1, datetime(2024, 1, 2, tzinfo=_TZ), _SYM_A, "buy", 10.0, 100, 3.0, 0.0))
    pf.update_market_price(_SYM_A, 12.0)
    pf.snapshot(datetime(2024, 1, 2, tzinfo=_TZ))
    pf.apply_trade(Trade(2, datetime(2024, 1, 3, tzinfo=_TZ), _SYM_A, "sell", 12.0, 100, 3.6, 1.2))
    pf.snapshot(datetime(2024, 1, 3, tzinfo=_TZ))

    return BacktestResult(
        config=BacktestConfig(
            symbol=_SYM_A,
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 31),
        ),
        portfolio=pf,
        bars_processed=2,
    )


class TestPortfolioReporter:
    def test_generates_html(self, tmp_path: Path) -> None:
        """生成 HTML 文件。"""
        result = _make_result()
        reporter = PortfolioReporter()
        report_path = reporter.generate(result, tmp_path)
        assert report_path.exists()
        assert report_path.name == "portfolio_report.html"

    def test_html_contains_chinese(self, tmp_path: Path) -> None:
        """HTML 包含中文内容。"""
        result = _make_result()
        reporter = PortfolioReporter()
        report_path = reporter.generate(result, tmp_path)
        content = report_path.read_text(encoding="utf-8")
        assert "组合回测报告" in content
        assert "业绩归因" in content

    def test_html_contains_metrics(self, tmp_path: Path) -> None:
        """HTML 包含核心指标。"""
        result = _make_result()
        reporter = PortfolioReporter()
        report_path = reporter.generate(result, tmp_path)
        content = report_path.read_text(encoding="utf-8")
        assert "夏普" in content
        assert "Sortino" in content
        assert "回撤" in content

    def test_with_correlation_prices(self, tmp_path: Path) -> None:
        """提供价格数据时包含相关性热力图。"""
        result = _make_result()
        prices = {
            _SYM_A: [10.0, 10.5, 11.0, 11.5, 12.0],
            _SYM_B: [50.0, 51.0, 52.0, 53.0, 54.0],
        }
        reporter = PortfolioReporter(prices=prices)
        report_path = reporter.generate(result, tmp_path)
        content = report_path.read_text(encoding="utf-8")
        assert "相关性" in content

    def test_empty_portfolio(self, tmp_path: Path) -> None:
        """空 portfolio 也能生成报告。"""
        pf = Portfolio.create(initial_cash=100000.0)
        result = BacktestResult(
            config=BacktestConfig(
                symbol=_SYM_A,
                start_date=date(2024, 1, 1),
                end_date=date(2024, 1, 31),
            ),
            portfolio=pf,
            bars_processed=0,
        )
        reporter = PortfolioReporter()
        report_path = reporter.generate(result, tmp_path)
        assert report_path.exists()
