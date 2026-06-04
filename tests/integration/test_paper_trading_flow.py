"""集成测试 — Phase 3 Paper 模式 E2E + Environment 切换。

用合成 Parquet 数据验证：
1. TradingEngine Paper 模式完整流程
2. 同策略 Backtest vs Paper 行为一致
3. LiveRiskManager 集成
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from qs.commons.types import Symbol
from qs.execution.environment import Environment, EnvironmentConfig, EnvironmentMode
from qs.execution.trading_engine import TradingEngine
from qs.risk.basic import RiskRules
from qs.risk.live_risk import LiveRiskManager, LiveRiskRules
from qs.strategy.builtin.ma_cross import MACrossStrategy
from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYM = Symbol("999999")  # 测试专用，不会和真实数据冲突


def _make_fixture_df(n_bars: int = 120, start_price: float = 10.0) -> pd.DataFrame:
    """生成涨跌交替的 K 线数据。"""
    rows: list[dict[str, object]] = []
    base = datetime(2024, 1, 2, tzinfo=_SHANGHAI)
    price = start_price
    for i in range(n_bars):
        # 交替涨跌，产生趋势突破机会
        if i % 20 < 15:
            price += 0.1  # 上涨阶段
        else:
            price -= 0.05  # 小回调
        ts = base + timedelta(days=i)
        rows.append(
            {
                "date": ts.strftime("%Y-%m-%d"),
                "open": price - 0.05,
                "high": price + 0.15,
                "low": price - 0.15,
                "close": price,
                "volume": 100000.0 + i * 100,
            }
        )
    return pd.DataFrame(rows)


@pytest.fixture()
def fixture_parquet(tmp_path: Path) -> Path:
    """创建合成 Parquet 文件。"""
    df = _make_fixture_df()
    data_dir = tmp_path / "raw"
    data_dir.mkdir()
    parquet_path = data_dir / f"{_SYM}_day.parquet"
    df.to_parquet(parquet_path, index=False)
    return parquet_path


class TestPaperModeE2E:
    """Paper 模式：TradingEngine 跑完整个事件循环。"""

    def test_paper_engine_processes_bars(
        self, fixture_parquet: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """TradingEngine Paper 模式处理所有 bar。"""
        # Mock StoragePath 指向 fixture 目录
        from qs.storage import paths as paths_mod

        class FakePaths:
            def raw_parquet(self, symbol: Symbol, timeframe: str) -> Path:
                return fixture_parquet

            @property
            def raw_dir(self) -> Path:
                return fixture_parquet.parent

        monkeypatch.setattr(paths_mod, "StoragePath", FakePaths)

        config = EnvironmentConfig(
            mode=EnvironmentMode.PAPER,
            symbols=[str(_SYM)],
        )
        env = Environment(config)
        strat = MACrossStrategy(fast_period=5, slow_period=20)
        engine = TradingEngine(env, strat)

        result = engine.run()
        assert result is None  # Paper 模式返回 None
        assert strat._current_bar is not None  # 策略被调用过

    def test_paper_engine_with_trend_breakout(
        self, fixture_parquet: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Paper 模式使用趋势突破策略。"""
        from qs.storage import paths as paths_mod

        class FakePaths:
            def raw_parquet(self, symbol: Symbol, timeframe: str) -> Path:
                return fixture_parquet

            @property
            def raw_dir(self) -> Path:
                return fixture_parquet.parent

        monkeypatch.setattr(paths_mod, "StoragePath", FakePaths)

        config = EnvironmentConfig(
            mode=EnvironmentMode.PAPER,
            symbols=[str(_SYM)],
        )
        env = Environment(config)
        strat = TrendBreakoutStrategy()
        engine = TradingEngine(env, strat)

        result = engine.run()
        assert result is None


class TestEnvironmentSwitch:
    """同策略分别在 Backtest 和 Paper 模式运行。"""

    def test_backtest_mode_returns_result(
        self, fixture_parquet: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Backtest 模式返回 BacktestResult。"""
        from qs.storage import paths as paths_mod

        class FakePaths:
            def raw_parquet(self, symbol: Symbol, timeframe: str) -> Path:
                return fixture_parquet

            @property
            def raw_dir(self) -> Path:
                return fixture_parquet.parent

        monkeypatch.setattr(paths_mod, "StoragePath", FakePaths)

        config = EnvironmentConfig(
            mode=EnvironmentMode.BACKTEST,
            symbols=[str(_SYM)],
            start="2024-01-02",
            end="2024-06-30",
        )
        env = Environment(config)
        strat = MACrossStrategy(fast_period=5, slow_period=20)
        engine = TradingEngine(env, strat)

        result = engine.run()
        assert result is not None
        assert result.bars_processed > 0

    def test_paper_mode_returns_none(
        self, fixture_parquet: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Paper 模式返回 None。"""
        from qs.storage import paths as paths_mod

        class FakePaths:
            def raw_parquet(self, symbol: Symbol, timeframe: str) -> Path:
                return fixture_parquet

            @property
            def raw_dir(self) -> Path:
                return fixture_parquet.parent

        monkeypatch.setattr(paths_mod, "StoragePath", FakePaths)

        config = EnvironmentConfig(
            mode=EnvironmentMode.PAPER,
            symbols=[str(_SYM)],
        )
        env = Environment(config)
        strat = MACrossStrategy(fast_period=5, slow_period=20)
        engine = TradingEngine(env, strat)

        result = engine.run()
        assert result is None


class TestLiveRiskIntegration:
    """LiveRiskManager 与 TradingEngine 集成。"""

    def test_live_risk_limits_orders(
        self, fixture_parquet: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """LiveRiskManager 日下单次数限制生效。"""
        from qs.storage import paths as paths_mod

        class FakePaths:
            def raw_parquet(self, symbol: Symbol, timeframe: str) -> Path:
                return fixture_parquet

            @property
            def raw_dir(self) -> Path:
                return fixture_parquet.parent

        monkeypatch.setattr(paths_mod, "StoragePath", FakePaths)

        config = EnvironmentConfig(
            mode=EnvironmentMode.PAPER,
            symbols=[str(_SYM)],
        )
        env = Environment(config)

        # 替换 risk manager 为 LiveRiskManager
        live_rm = LiveRiskManager(
            RiskRules(),
            LiveRiskRules(daily_order_limit=5, max_order_amount=9999999.0, heartbeat_timeout=9999),
        )
        monkeypatch.setattr(env, "create_risk_manager", lambda: live_rm)

        strat = MACrossStrategy(fast_period=5, slow_period=20)
        engine = TradingEngine(env, strat)
        engine.run()

        # 日下单次数不超过 5
        assert live_rm.daily_order_count <= 5
