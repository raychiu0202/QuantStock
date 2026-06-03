"""qs/execution/batch_runner.py 单元测试。

验证 BatchResult 提取和 BatchRunner 逻辑。
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from qs.backtest.types import BacktestConfig, BacktestResult
from qs.commons.types import Symbol
from qs.execution.batch_runner import _extract_metrics
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.snapshot import EquitySnapshot
from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")


def _make_result(
    initial: float = 100000.0,
    final_equity: float = 110000.0,
    num_trades: int = 0,
) -> BacktestResult:
    """构造测试用 BacktestResult。"""
    pf = Portfolio.create(initial_cash=initial)

    # 模拟权益曲线
    n = 10
    for i in range(n):
        equity = initial + (final_equity - initial) * (i + 1) / n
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

    # 手动设置现金到最终值
    pf.cash = final_equity

    config = BacktestConfig(
        symbol=Symbol("000001"),
        start_date=date(2024, 1, 1),
        end_date=date(2024, 12, 31),
    )
    return BacktestResult(
        config=config,
        portfolio=pf,
        bars_processed=n,
    )


class TestExtractMetrics:
    def test_basic_profit(self) -> None:
        """盈利场景。"""
        bt_result = _make_result(initial=100000.0, final_equity=110000.0)
        result = _extract_metrics(bt_result)
        assert result.total_return == 10.0
        assert result.max_drawdown == 0.0
        assert result.num_trades == 0

    def test_loss(self) -> None:
        """亏损场景。"""
        bt_result = _make_result(initial=100000.0, final_equity=90000.0)
        result = _extract_metrics(bt_result)
        assert result.total_return == -10.0

    def test_with_drawdown(self) -> None:
        """含回撤。"""
        pf = Portfolio.create(100000.0)
        # 先涨到 120000
        pf._peak_equity = 120000.0
        pf.cash = 108000.0
        pf.equity_curve.append(
            EquitySnapshot(
                timestamp=datetime(2024, 1, 1, tzinfo=_SHANGHAI),
                cash=120000.0,
                position_value=0.0,
                total_equity=120000.0,
                unrealized_pnl=0.0,
                realized_pnl=20000.0,
            )
        )
        pf.equity_curve.append(
            EquitySnapshot(
                timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
                cash=108000.0,
                position_value=0.0,
                total_equity=108000.0,
                unrealized_pnl=0.0,
                realized_pnl=8000.0,
            )
        )

        config = BacktestConfig(
            symbol=Symbol("000001"),
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
        )
        bt_result = BacktestResult(config=config, portfolio=pf, bars_processed=2)

        metrics = _extract_metrics(bt_result)
        assert metrics.max_drawdown == 10.0  # (120000-108000)/120000 = 10%


class TestBatchRunnerValidation:
    def test_no_targets_raises(self) -> None:
        """不指定标的列表应报错。"""
        from qs.execution.batch_runner import BatchRunner

        strat = TrendBreakoutStrategy()
        runner = BatchRunner("2024-01-01", "2024-12-31", strat)
        try:
            runner.run()
            raise AssertionError("应抛出 ValueError")
        except ValueError:
            pass
