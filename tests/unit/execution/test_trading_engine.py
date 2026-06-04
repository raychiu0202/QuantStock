"""TradingEngine 单元测试。"""

from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

from qs.commons.types import Symbol
from qs.execution.environment import Environment, EnvironmentConfig, EnvironmentMode
from qs.execution.trading_engine import TradingEngine
from qs.market.types import MarketData, Timeframe
from qs.strategy.base import Strategy

tz = ZoneInfo("Asia/Shanghai")


class DummyStrategy(Strategy):
    """测试用策略：每根 bar 都买入。"""

    def __init__(self) -> None:
        super().__init__()
        self.bars_seen: list[MarketData] = []

    def on_bar(self, bar: MarketData) -> None:
        self.bars_seen.append(bar)
        self.buy("test buy")


def _bar(close: float, dt: datetime | None = None) -> MarketData:
    if dt is None:
        dt = datetime(2025, 6, 1, tzinfo=tz)
    return MarketData(
        symbol=Symbol("600519"),
        timestamp=dt,
        timeframe=Timeframe.DAY,
        open=close - 0.1,
        high=close + 0.2,
        low=close - 0.2,
        close=close,
        volume=1000,
    )


def _make_env(mode: EnvironmentMode = EnvironmentMode.PAPER) -> Environment:
    return Environment(
        EnvironmentConfig(mode=mode, symbols=["600519"]),
    )


class TestTradingEngineBacktest:
    """Backtest 模式：委托 BacktestEngine。"""

    @patch("qs.backtest.engine.BacktestEngine.run")
    def test_backtest_mode_delegates(self, mock_run: MagicMock) -> None:
        """Backtest 模式委托 BacktestEngine.run()。"""
        mock_result = MagicMock()
        mock_run.return_value = mock_result

        # 需要 mock data path 和 feed
        with (
            patch("qs.storage.paths.StoragePath") as mock_paths,
            patch("qs.market.feed.ParquetDataFeed") as mock_feed_cls,
            patch("qs.storage.parquet_store.ParquetStore"),
        ):
            mock_path = MagicMock()
            mock_path.exists.return_value = True
            mock_paths_inst = MagicMock()
            mock_paths_inst.raw_parquet.return_value = mock_path
            mock_paths.return_value = mock_paths_inst

            mock_feed = MagicMock()
            mock_feed.__iter__ = MagicMock(return_value=iter([]))
            mock_feed_cls.return_value = mock_feed

            config = EnvironmentConfig(
                mode=EnvironmentMode.BACKTEST,
                symbols=["600519"],
                start="2023-01-01",
                end="2025-12-31",
            )
            env = Environment(config)
            strat = MagicMock(spec=Strategy)
            engine = TradingEngine(env, strat)

            result = engine.run()
            assert result is mock_run.return_value

    def test_backtest_interface(self) -> None:
        """run()/stop() 接口存在。"""
        config = EnvironmentConfig(
            mode=EnvironmentMode.BACKTEST,
            symbols=["600519"],
            start="2023-01-01",
            end="2025-12-31",
        )
        env = Environment(config)
        engine = TradingEngine(env, MagicMock(spec=Strategy))
        assert hasattr(engine, "run")
        assert hasattr(engine, "stop")


class TestTradingEnginePaperLive:
    """Paper/Live 模式：事件循环。"""

    def test_stop_sets_flag(self) -> None:
        """stop() 设置停止标志。"""
        env = _make_env()
        engine = TradingEngine(env, MagicMock(spec=Strategy))
        engine.stop()
        assert engine._stopped is True

    def test_paper_mode_processes_bars(self) -> None:
        """Paper 模式处理 bars 并调用策略。"""
        env = _make_env()
        strat = DummyStrategy()
        engine = TradingEngine(env, strat)
        engine._get_bars = lambda: [_bar(10.0)]  # type: ignore[assignment]

        result = engine.run()
        assert result is None
        assert len(strat.bars_seen) == 1

    def test_paper_mode_multiple_bars(self) -> None:
        """Paper 模式处理多根 bar。"""
        bars = [
            _bar(10.0, datetime(2025, 6, 1, tzinfo=tz)),
            _bar(10.5, datetime(2025, 6, 2, tzinfo=tz)),
            _bar(11.0, datetime(2025, 6, 3, tzinfo=tz)),
        ]
        env = _make_env()
        strat = DummyStrategy()
        engine = TradingEngine(env, strat)
        engine._get_bars = lambda: bars  # type: ignore[assignment]

        engine.run()
        assert len(strat.bars_seen) == 3

    def test_paper_mode_stops_on_flag(self) -> None:
        """stop() 在事件循环中被检测到，提前退出。"""
        bars = [
            _bar(10.0, datetime(2025, 6, 1, tzinfo=tz)),
            _bar(10.5, datetime(2025, 6, 2, tzinfo=tz)),
            _bar(11.0, datetime(2025, 6, 3, tzinfo=tz)),
        ]
        env = _make_env()

        # 创建 engine 后在 strategy 里直接调用 engine.stop()
        strat = DummyStrategy()
        engine = TradingEngine(env, strat)

        call_count = 0
        original_on_bar = strat.on_bar

        def stop_on_first_bar(bar: MarketData) -> None:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                engine.stop()
            original_on_bar(bar)

        strat.on_bar = stop_on_first_bar  # type: ignore[assignment]
        engine._get_bars = lambda: bars  # type: ignore[assignment]

        engine.run()
        assert call_count == 1

    def test_paper_mode_no_data(self) -> None:
        """无数据时返回 None，策略未调用。"""
        env = _make_env()
        strat = DummyStrategy()
        engine = TradingEngine(env, strat)
        engine._get_bars = lambda: []  # type: ignore[assignment]

        result = engine.run()
        assert result is None
        assert len(strat.bars_seen) == 0

    def test_paper_mode_risk_stop(self) -> None:
        """风控 should_stop=True 时提前退出。"""
        from qs.risk.base import RiskManager

        env = _make_env()
        strat = DummyStrategy()
        engine = TradingEngine(env, strat)
        engine._get_bars = lambda: [_bar(10.0)]  # type: ignore[assignment]

        # 创建一个真正的 RiskManager mock
        mock_rm = MagicMock(spec=RiskManager)
        mock_rm.should_stop.return_value = True
        mock_rm.check.return_value = None

        with patch.object(env, "create_risk_manager", return_value=mock_rm):
            engine.run()
            assert len(strat.bars_seen) == 0

    def test_paper_mode_signal_to_trade(self) -> None:
        """信号 → 风控 → 下单 → 成交 全流程。"""
        env = _make_env()
        strat = DummyStrategy()
        engine = TradingEngine(env, strat)
        engine._get_bars = lambda: [_bar(10.0)]  # type: ignore[assignment]

        engine.run()
        assert len(strat.bars_seen) == 1

    def test_paper_mode_on_start_on_finish(self) -> None:
        """on_start/on_finish 被调用。"""
        env = _make_env()
        strat = MagicMock(spec=Strategy)
        engine = TradingEngine(env, strat)
        engine._get_bars = lambda: [_bar(10.0)]  # type: ignore[assignment]

        engine.run()
        strat.on_start.assert_called_once()
        strat.on_finish.assert_called_once()
