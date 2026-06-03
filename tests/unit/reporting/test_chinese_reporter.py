"""ChineseReporter 单元测试。"""

from __future__ import annotations

import warnings
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from qs.backtest.types import BacktestConfig, BacktestResult
from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.trade import Trade
from qs.reporting.chinese_reporter import ChineseReporter

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("510300")


def _make_result_with_equity() -> BacktestResult:
    """构造有 20 条权益快照的结果。"""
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


class TestChineseReporter:
    def test_returns_output_dir(self, tmp_path: Path) -> None:
        """generate 返回 output_dir。"""
        result = _make_result_with_equity()
        reporter = ChineseReporter()
        output = reporter.generate(result, tmp_path / "report")
        assert output == tmp_path / "report"

    def test_generates_html(self, tmp_path: Path) -> None:
        """输出 report.html 文件。"""
        result = _make_result_with_equity()
        reporter = ChineseReporter()
        reporter.generate(result, tmp_path / "report")
        assert (tmp_path / "report" / "report.html").exists()
        html = (tmp_path / "report" / "report.html").read_text(encoding="utf-8")
        assert len(html) > 100

    def test_html_contains_chinese(self, tmp_path: Path) -> None:
        """HTML 包含中文指标。"""
        result = _make_result_with_equity()
        reporter = ChineseReporter()
        reporter.generate(result, tmp_path / "report")
        html = (tmp_path / "report" / "report.html").read_text(encoding="utf-8")
        assert "总收益率" in html
        assert "最大回撤" in html
        assert "胜率" in html
        assert "资金曲线" in html
        assert "回测报告" in html
        assert "大白话" not in html  # "大白话"是内部术语，不出现在报告里

    def test_html_is_self_contained(self, tmp_path: Path) -> None:
        """HTML 无外部依赖（无 <link> / <script src>）。"""
        result = _make_result_with_equity()
        reporter = ChineseReporter()
        reporter.generate(result, tmp_path / "report")
        html = (tmp_path / "report" / "report.html").read_text(encoding="utf-8")
        assert "<link" not in html
        assert "<script src" not in html

    def test_also_outputs_csv(self, tmp_path: Path) -> None:
        """同时输出 CSV。"""
        result = _make_result_with_equity()
        reporter = ChineseReporter()
        reporter.generate(result, tmp_path / "report")
        assert (tmp_path / "report" / "trades.csv").exists()
        assert (tmp_path / "report" / "equity.csv").exists()

    def test_short_equity_no_crash(self, tmp_path: Path) -> None:
        """无权益快照时不崩溃。"""
        config = BacktestConfig(
            symbol=_SYMBOL,
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 31),
        )
        pf = Portfolio.create(initial_cash=100000.0)
        result = BacktestResult(config=config, portfolio=pf, bars_processed=0)
        reporter = ChineseReporter()
        reporter.generate(result, tmp_path / "report")
        assert (tmp_path / "report" / "report.html").exists()
        assert (tmp_path / "report" / "trades.csv").exists()

    def test_stopped_by_risk_flag(self, tmp_path: Path) -> None:
        """风控终止时 HTML 提及。"""
        result = _make_result_with_equity()
        config = BacktestConfig(
            symbol=_SYMBOL,
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 31),
        )
        result = BacktestResult(
            config=config,
            portfolio=result.portfolio,
            bars_processed=10,
            stopped_by_risk=True,
        )
        reporter = ChineseReporter()
        reporter.generate(result, tmp_path / "report")
        html = (tmp_path / "report" / "report.html").read_text(encoding="utf-8")
        assert "风控" in html
