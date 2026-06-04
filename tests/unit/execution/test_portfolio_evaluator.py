"""PortfolioEvaluator 单元测试。"""

from datetime import datetime
from zoneinfo import ZoneInfo

from qs.commons.types import Symbol
from qs.execution.portfolio_evaluator import PortfolioEvaluator
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.snapshot import EquitySnapshot

_TZ = ZoneInfo("Asia/Shanghai")


def _snapshot(equity: float, idx: int) -> EquitySnapshot:
    return EquitySnapshot(
        timestamp=datetime(2024, 1, 2, tzinfo=_TZ) + __import__("datetime").timedelta(days=idx),
        cash=equity * 0.5,
        position_value=equity * 0.5,
        total_equity=equity,
        unrealized_pnl=0.0,
        realized_pnl=0.0,
    )


class TestSharpeRatio:
    def test_positive_sharpe(self) -> None:
        """正收益 → 正夏普。"""
        pf = Portfolio.create(initial_cash=100000.0)
        # 模拟上涨曲线
        for i in range(20):
            pf.equity_curve.append(_snapshot(100000 + i * 500, i))

        ev = PortfolioEvaluator()
        m = ev.evaluate(pf, risk_free_rate=0.0)
        assert m.sharpe_ratio > 0

    def test_negative_sharpe(self) -> None:
        """亏损 → 负夏普。"""
        pf = Portfolio.create(initial_cash=100000.0)
        for i in range(20):
            pf.equity_curve.append(_snapshot(100000 - i * 500, i))

        ev = PortfolioEvaluator()
        m = ev.evaluate(pf, risk_free_rate=0.0)
        assert m.sharpe_ratio < 0


class TestSortinoRatio:
    def test_mixed_returns(self) -> None:
        """有涨有跌 → Sortino 有意义。"""
        pf = Portfolio.create(initial_cash=100000.0)
        # 涨跌交替但有正收益
        equities = [100000, 102000, 101000, 104000, 103000, 106000, 105000, 108000]
        for i, eq in enumerate(equities):
            pf.equity_curve.append(_snapshot(eq, i))

        ev = PortfolioEvaluator()
        m = ev.evaluate(pf, risk_free_rate=0.0)
        # 有下行波动时 Sortino 应该被计算
        assert m.sortino_ratio != 0.0

    def test_all_positive_no_downside(self) -> None:
        """全正收益 → 无下行波动 → Sortino = 0。"""
        pf = Portfolio.create(initial_cash=100000.0)
        for i in range(20):
            pf.equity_curve.append(_snapshot(100000 + i * 300, i))

        ev = PortfolioEvaluator()
        m = ev.evaluate(pf, risk_free_rate=0.0)
        # 无下行波动，Sortino = 0
        assert m.sortino_ratio == 0.0


class TestMaxDrawdown:
    def test_no_drawdown(self) -> None:
        """持续上涨无回撤。"""
        pf = Portfolio.create(initial_cash=100000.0)
        for i in range(10):
            pf.equity_curve.append(_snapshot(100000 + i * 1000, i))

        ev = PortfolioEvaluator()
        m = ev.evaluate(pf)
        assert m.max_drawdown == 0.0

    def test_drawdown(self) -> None:
        """有回撤。"""
        pf = Portfolio.create(initial_cash=100000.0)
        equities = [100000, 110000, 120000, 90000, 95000]
        for i, eq in enumerate(equities):
            pf.equity_curve.append(_snapshot(eq, i))

        ev = PortfolioEvaluator()
        m = ev.evaluate(pf)
        # 回撤从 120000 到 90000 = 25%
        assert m.max_drawdown > 0.2


class TestReturns:
    def test_positive_return(self) -> None:
        """正收益。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.equity_curve.append(_snapshot(110000, 0))

        ev = PortfolioEvaluator()
        m = ev.evaluate(pf)
        assert m.total_return > 0

    def test_annual_return(self) -> None:
        """年化收益合理。"""
        pf = Portfolio.create(initial_cash=100000.0)
        for i in range(245):  # 1 年
            pf.equity_curve.append(_snapshot(100000 + i * 10, i))

        ev = PortfolioEvaluator()
        m = ev.evaluate(pf)
        assert m.annual_return > 0


class TestCalmarRatio:
    def test_calmar(self) -> None:
        """Calmar = 年化收益 / 最大回撤。"""
        pf = Portfolio.create(initial_cash=100000.0)
        equities = [100000, 110000, 105000, 115000]
        for i, eq in enumerate(equities):
            pf.equity_curve.append(_snapshot(eq, i))

        ev = PortfolioEvaluator()
        m = ev.evaluate(pf)
        assert m.calmar_ratio != 0  # 有意义


class TestDiversificationRatio:
    def test_with_prices(self) -> None:
        """提供价格数据时计算分散化比率。"""
        pf = Portfolio.create(initial_cash=100000.0)
        for i in range(20):
            pf.equity_curve.append(_snapshot(100000 + i * 200, i))

        prices = {
            Symbol("600519"): [100 + i * 0.5 for i in range(25)],
            Symbol("000858"): [50 + i * 0.3 for i in range(25)],
        }

        ev = PortfolioEvaluator()
        m = ev.evaluate(pf, prices=prices)
        assert m.diversification_ratio > 0


class TestFormatReport:
    def test_report_format(self) -> None:
        """报告格式正确。"""
        pf = Portfolio.create(initial_cash=100000.0)
        for i in range(20):
            pf.equity_curve.append(_snapshot(100000 + i * 500, i))

        ev = PortfolioEvaluator()
        m = ev.evaluate(pf)
        report = ev.format_report(m)
        assert "夏普" in report
        assert "Sortino" in report
        assert "回撤" in report
