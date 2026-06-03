"""T5.1.1: BacktestConfig + BacktestResult 单元测试。"""

from __future__ import annotations

from datetime import date
from zoneinfo import ZoneInfo

from qs.backtest.types import BacktestConfig, BacktestResult
from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio

_SYMBOL = Symbol("510300")
_SHANGHAI = ZoneInfo("Asia/Shanghai")


class TestBacktestConfig:
    def test_frozen(self) -> None:
        """TS-1: BacktestConfig frozen。"""
        config = BacktestConfig(
            symbol=_SYMBOL,
            start_date=date(2020, 1, 1),
            end_date=date(2024, 12, 31),
        )
        try:
            config.symbol = Symbol("000001")  # type: ignore[misc]
            raise AssertionError("Should be frozen")
        except AttributeError:
            pass

    def test_defaults(self) -> None:
        """TS-3: 默认值正确。"""
        config = BacktestConfig(
            symbol=_SYMBOL,
            start_date=date(2020, 1, 1),
            end_date=date(2024, 12, 31),
        )
        assert config.initial_cash == 100000.0
        assert config.commission_rate == 0.0003
        assert config.stamp_duty_rate == 0.001
        assert config.slippage_rate == 0.001
        assert config.strategy_name == ""


class TestBacktestResult:
    def test_frozen(self) -> None:
        """TS-2: BacktestResult frozen。"""
        config = BacktestConfig(
            symbol=_SYMBOL,
            start_date=date(2020, 1, 1),
            end_date=date(2024, 12, 31),
        )
        pf = Portfolio.create(initial_cash=100000.0)
        result = BacktestResult(
            config=config,
            portfolio=pf,
            bars_processed=100,
        )
        try:
            result.bars_processed = 200  # type: ignore[misc]
            raise AssertionError("Should be frozen")
        except AttributeError:
            pass

    def test_portfolio_accessible(self) -> None:
        """TS-4: portfolio 引用可访问 equity_curve/trades。"""
        config = BacktestConfig(
            symbol=_SYMBOL,
            start_date=date(2020, 1, 1),
            end_date=date(2024, 12, 31),
        )
        pf = Portfolio.create(initial_cash=100000.0)
        result = BacktestResult(
            config=config,
            portfolio=pf,
            bars_processed=100,
        )
        assert result.portfolio is pf
        assert result.portfolio.equity_curve is not None
        assert result.portfolio.trades is not None
