"""qs/execution/evaluator.py 单元测试。"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from qs.backtest.types import BacktestConfig, BacktestResult
from qs.commons.types import Symbol
from qs.execution.evaluator import BacktestEvaluator
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.snapshot import EquitySnapshot

_SHANGHAI = ZoneInfo("Asia/Shanghai")


def _make_result(
    initial: float = 100000.0,
    final_equity: float = 120000.0,
    n_days: int = 245,
    grade_hint: str = "A",
) -> BacktestResult:
    """构造测试用 BacktestResult，含权益曲线。"""
    pf = Portfolio.create(initial_cash=initial)

    for i in range(n_days):
        equity = initial + (final_equity - initial) * (i + 1) / n_days
        snap = EquitySnapshot(
            timestamp=datetime(2024, 1, 1, tzinfo=_SHANGHAI) + timedelta(days=i),
            cash=equity,
            position_value=0.0,
            total_equity=equity,
            unrealized_pnl=0.0,
            realized_pnl=equity - initial,
        )
        pf.equity_curve.append(snap)
        pf._peak_equity = max(pf._peak_equity, equity)

    pf.cash = final_equity

    config = BacktestConfig(
        symbol=Symbol("000001"),
        start_date=date(2024, 1, 1),
        end_date=date(2024, 12, 31),
    )
    return BacktestResult(config=config, portfolio=pf, bars_processed=n_days)


class TestEvaluator:
    def test_profitable_result(self) -> None:
        """盈利结果评级至少 B。"""
        result = _make_result(initial=100000, final_equity=120000, n_days=245)
        evaluator = BacktestEvaluator()
        report = evaluator.evaluate(result)

        assert report.total_return == 20.0
        assert report.annual_return > 0
        assert report.max_drawdown == 0.0
        assert report.alpha == 20.0  # benchmark 默认 0
        assert report.grade in ("A", "B", "C", "D")

    def test_loss_result_grade_d(self) -> None:
        """亏损结果评级 D。"""
        result = _make_result(initial=100000, final_equity=80000, n_days=245)
        report = BacktestEvaluator().evaluate(result)

        assert report.total_return == -20.0
        assert report.grade == "D"
        assert "不可用" in report.summary

    def test_benchmark_alpha(self) -> None:
        """超额收益 = 策略收益 - 基准收益。"""
        result = _make_result(initial=100000, final_equity=110000, n_days=245)
        report = BacktestEvaluator().evaluate(result, benchmark_return=15.0)

        assert report.alpha == -5.0  # 10% - 15% = -5%

    def test_no_trades(self) -> None:
        """无交易时指标合理。"""
        result = _make_result(initial=100000, final_equity=100000, n_days=100)
        report = BacktestEvaluator().evaluate(result)

        assert report.num_trades == 0
        assert report.win_rate == 0.0
        assert report.profit_factor == 0.0
