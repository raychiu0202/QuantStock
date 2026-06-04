"""Environment 单元测试。"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from qs.execution.environment import Environment, EnvironmentConfig, EnvironmentMode


class TestEnvironmentMode:
    def test_backtest_mode(self) -> None:
        assert EnvironmentMode.BACKTEST.value == "backtest"

    def test_paper_mode(self) -> None:
        assert EnvironmentMode.PAPER.value == "paper"

    def test_live_mode(self) -> None:
        assert EnvironmentMode.LIVE.value == "live"


class TestEnvironmentConfig:
    def test_basic_config(self) -> None:
        config = EnvironmentConfig(
            mode=EnvironmentMode.BACKTEST,
            symbols=["600519"],
            start="2023-01-01",
            end="2025-12-31",
        )
        assert config.mode == EnvironmentMode.BACKTEST
        assert len(config.symbols) == 1
        assert config.initial_cash == 100000.0

    def test_custom_fees(self) -> None:
        config = EnvironmentConfig(
            mode=EnvironmentMode.BACKTEST,
            symbols=["600519"],
            start="2023-01-01",
            end="2025-12-31",
            commission_rate=0.0005,
            stamp_duty_rate=0.002,
            slippage_rate=0.005,
        )
        assert config.commission_rate == 0.0005
        assert config.stamp_duty_rate == 0.002
        assert config.slippage_rate == 0.005

    def test_validate_empty_symbols(self) -> None:
        config = EnvironmentConfig(
            mode=EnvironmentMode.BACKTEST,
            symbols=[],
            start="2023-01-01",
            end="2025-12-31",
        )
        with pytest.raises(ValueError, match="symbol"):
            config.validate()

    def test_validate_backtest_needs_dates(self) -> None:
        config = EnvironmentConfig(
            mode=EnvironmentMode.BACKTEST,
            symbols=["600519"],
        )
        with pytest.raises(ValueError, match="start"):
            config.validate()

    def test_validate_paper_no_dates_ok(self) -> None:
        config = EnvironmentConfig(
            mode=EnvironmentMode.PAPER,
            symbols=["600519"],
        )
        config.validate()  # 不抛异常

    def test_custom_cash(self) -> None:
        config = EnvironmentConfig(
            mode=EnvironmentMode.PAPER,
            symbols=["600519"],
            initial_cash=500000.0,
        )
        assert config.initial_cash == 500000.0


class TestEnvironment:
    def test_mode_property(self) -> None:
        config = EnvironmentConfig(
            mode=EnvironmentMode.BACKTEST,
            symbols=["600519"],
            start="2023-01-01",
            end="2025-12-31",
        )
        env = Environment(config)
        assert env.mode == EnvironmentMode.BACKTEST

    def test_create_broker(self) -> None:
        config = EnvironmentConfig(
            mode=EnvironmentMode.BACKTEST,
            symbols=["600519"],
            start="2023-01-01",
            end="2025-12-31",
        )
        env = Environment(config)
        broker = env.create_broker()
        assert broker is not None

    def test_create_risk_manager(self) -> None:
        config = EnvironmentConfig(
            mode=EnvironmentMode.BACKTEST,
            symbols=["600519"],
            start="2023-01-01",
            end="2025-12-31",
        )
        env = Environment(config)
        rm = env.create_risk_manager()
        assert rm is not None

    def test_create_portfolio(self) -> None:
        config = EnvironmentConfig(
            mode=EnvironmentMode.BACKTEST,
            symbols=["600519"],
            start="2023-01-01",
            end="2025-12-31",
            initial_cash=200000.0,
        )
        env = Environment(config)
        portfolio = env.create_portfolio()
        assert portfolio.cash == 200000.0

    def test_run_backtest_wrong_mode(self) -> None:
        config = EnvironmentConfig(
            mode=EnvironmentMode.PAPER,
            symbols=["600519"],
        )
        env = Environment(config)
        with pytest.raises(ValueError, match="BACKTEST"):
            env.run_backtest(MagicMock())

    @patch("qs.backtest.engine.BacktestEngine")
    @patch("qs.execution.environment.Environment._create_backtest_feed")
    def test_run_backtest_creates_engine(
        self, mock_feed: MagicMock, mock_engine_cls: MagicMock
    ) -> None:
        mock_feed.return_value = MagicMock()
        mock_result = MagicMock()
        mock_engine_inst = MagicMock()
        mock_engine_inst.run.return_value = mock_result
        mock_engine_cls.return_value = mock_engine_inst

        config = EnvironmentConfig(
            mode=EnvironmentMode.BACKTEST,
            symbols=["600519"],
            start="2023-01-01",
            end="2025-12-31",
        )
        env = Environment(config)
        result = env.run_backtest(MagicMock())

        assert result is mock_result
        mock_engine_inst.run.assert_called_once()

    def test_stop(self) -> None:
        config = EnvironmentConfig(
            mode=EnvironmentMode.PAPER,
            symbols=["600519"],
        )
        env = Environment(config)
        env.stop()
        assert env._stopped is True
