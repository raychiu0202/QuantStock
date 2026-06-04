"""PortfolioRunner 单元测试。"""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

import pytest

from qs.commons.types import Symbol
from qs.execution.portfolio_runner import PortfolioRunner
from qs.market.types import MarketData, Timeframe
from qs.strategy.base import Strategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")


def _bar(symbol: str, close: float, day: int) -> MarketData:
    return MarketData(
        symbol=Symbol(symbol),
        timestamp=date(2024, 1, day).replace(tzinfo=_SHANGHAI),
        timeframe=Timeframe.DAY,
        open=close - 0.1,
        high=close + 0.2,
        low=close - 0.2,
        close=close,
        volume=100000.0,
    )


class _DummyStrategy(Strategy):
    def __init__(self) -> None:
        super().__init__()
        self._bought: set[str] = set()

    def on_bar(self, bar: MarketData) -> None:
        sym = str(bar.symbol)
        if sym not in self._bought:
            self.buy("test", quantity=100)
            self._bought.add(sym)


class TestBuilderChain:
    def test_strategy_factory_returns_self(self) -> None:
        """Builder 方法返回 self 支持链式调用。"""
        runner = PortfolioRunner(["600519"], "2024-01-01", "2024-12-31")
        result = runner.strategy_factory(_DummyStrategy)
        assert result is runner

    def test_cash_returns_self(self) -> None:
        runner = PortfolioRunner(["600519"], "2024-01-01", "2024-12-31")
        result = runner.cash(500000)
        assert result is runner

    def test_fees_returns_self(self) -> None:
        runner = PortfolioRunner(["600519"], "2024-01-01", "2024-12-31")
        result = runner.fees(0.0005, 0.002)
        assert result is runner

    def test_slippage_returns_self(self) -> None:
        runner = PortfolioRunner(["600519"], "2024-01-01", "2024-12-31")
        result = runner.slippage(0.002)
        assert result is runner

    def test_full_chain(self) -> None:
        """完整链式调用不报错。"""
        runner = (
            PortfolioRunner(["600519", "000858"], "2024-01-01", "2024-12-31")
            .strategy_factory(_DummyStrategy)
            .cash(200000)
            .fees(0.0003, 0.001)
            .slippage(0.001)
        )
        assert runner._initial_cash == 200000
        assert runner._commission_rate == 0.0003
        assert runner._slippage_rate == 0.001


class TestRunValidation:
    def test_no_strategy_factory_raises(self) -> None:
        """未设置 strategy_factory 时 run() 抛 ValueError。"""
        runner = PortfolioRunner(["600519"], "2024-01-01", "2024-12-31")
        with pytest.raises(ValueError, match="strategy_factory"):
            runner.run()

    def test_empty_symbols_raises(self) -> None:
        """空 symbols 列表时 run() 抛 ValueError。"""
        runner = PortfolioRunner([], "2024-01-01", "2024-12-31")
        runner._strategy_factory = _DummyStrategy
        with pytest.raises(ValueError, match="symbol"):
            runner.run()

    def test_no_data_files_raises(self) -> None:
        """无数据文件时 run() 抛 ValueError。"""
        runner = PortfolioRunner(["NOSYMBOL"], "2024-01-01", "2024-12-31")
        runner._strategy_factory = _DummyStrategy
        with pytest.raises(ValueError, match="无可用数据"):
            runner.run()


class TestRunWithMockedData:
    @patch("qs.execution.portfolio_runner.BacktestEngine")
    @patch("qs.execution.portfolio_runner.StoragePath")
    @patch("qs.execution.portfolio_runner.ParquetStore")
    def test_run_assembles_engine_correctly(
        self,
        mock_store_cls: MagicMock,
        mock_paths_cls: MagicMock,
        mock_engine_cls: MagicMock,
    ) -> None:
        """run() 正确装配 BacktestEngine 组件。"""
        # 模拟数据路径存在
        mock_path = MagicMock()
        mock_path.exists.return_value = True
        mock_paths_inst = MagicMock()
        mock_paths_inst.raw_parquet.return_value = mock_path
        mock_paths_cls.return_value = mock_paths_inst

        # 模拟 DataFeed
        mock_feed = MagicMock()

        # 模拟引擎返回
        mock_result = MagicMock()
        mock_engine_inst = MagicMock()
        mock_engine_inst.run.return_value = mock_result
        mock_engine_cls.return_value = mock_engine_inst

        with patch("qs.execution.portfolio_runner._load_feed", return_value=mock_feed):
            runner = (
                PortfolioRunner(["600519"], "2024-01-01", "2024-12-31")
                .strategy_factory(_DummyStrategy)
                .cash(100000)
            )
            result = runner.run()

        assert result is mock_result
        mock_engine_inst.run.assert_called_once()

    @patch("qs.execution.portfolio_runner.BacktestEngine")
    @patch("qs.execution.portfolio_runner.StoragePath")
    @patch("qs.execution.portfolio_runner.ParquetStore")
    def test_custom_fees_and_slippage_passed(
        self,
        mock_store_cls: MagicMock,
        mock_paths_cls: MagicMock,
        mock_engine_cls: MagicMock,
    ) -> None:
        """自定义费率和滑点正确传递给 SimulatedBroker。"""
        mock_path = MagicMock()
        mock_path.exists.return_value = True
        mock_paths_inst = MagicMock()
        mock_paths_inst.raw_parquet.return_value = mock_path
        mock_paths_cls.return_value = mock_paths_inst

        mock_feed = MagicMock()
        mock_result = MagicMock()
        mock_engine_inst = MagicMock()
        mock_engine_inst.run.return_value = mock_result
        mock_engine_cls.return_value = mock_engine_inst

        with patch("qs.execution.portfolio_runner._load_feed", return_value=mock_feed):
            runner = (
                PortfolioRunner(["600519"], "2024-01-01", "2024-12-31")
                .strategy_factory(_DummyStrategy)
                .cash(100000)
                .fees(0.0005, 0.002)
                .slippage(0.005)
            )
            runner.run()

        # 验证引擎被创建（费率通过 config 传递）
        call_kwargs = mock_engine_cls.call_args
        config = call_kwargs.kwargs.get("config") or call_kwargs[1].get("config")
        assert config.slippage_rate == 0.005
        assert config.commission_rate == 0.0005
