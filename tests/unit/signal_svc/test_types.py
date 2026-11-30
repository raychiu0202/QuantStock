"""信号数据类型测试。"""

from __future__ import annotations

from qs.signal.types import DailySignalReport, Holding, SignalConfig, SymbolAction
from qs.strategy.builtin.trend_follow import DEFAULT_UNIVERSE


class TestHolding:
    def test_create(self) -> None:
        h = Holding(symbol="600519", entry_price=1800.0, quantity=100, entry_date="2026-01-15")
        assert h.symbol == "600519"
        assert h.entry_price == 1800.0
        assert h.quantity == 100
        assert h.entry_date == "2026-01-15"
        assert h.initial_stop_distance == 0.0
        assert h.added is False

    def test_strategy_state_mutable(self) -> None:
        h = Holding(symbol="600519", entry_price=1800.0, quantity=100, entry_date="2026-01-15")
        h.stop_price = 1700.0
        h.below_ma20_count += 1
        assert h.stop_price == 1700.0
        assert h.below_ma20_count == 1


class TestSymbolAction:
    def test_create(self) -> None:
        a = SymbolAction(
            symbol="000858",
            name="000858",
            state="空仓",
            action="entry",
            quantity=300,
            price=128.5,
            stop_price=120.5,
            reason="右侧突破",
        )
        assert a.action == "entry"
        assert a.quantity == 300


class TestDailySignalReport:
    def test_empty_report(self) -> None:
        r = DailySignalReport(
            date="2026-11-30",
            data_date="2026-11-28",
            market_regime="ranging",
            position_cap=0.5,
            capital=100_000.0,
            equity=100_000.0,
            actions=[],
        )
        assert r.market_regime == "ranging"
        assert r.actions == []


class TestSignalConfig:
    def test_defaults(self) -> None:
        cfg = SignalConfig()
        assert cfg.symbols == DEFAULT_UNIVERSE
        assert cfg.capital == 100_000.0
        assert cfg.risk_per_trade == 0.005
        assert cfg.max_positions == 5
        assert cfg.index_symbol == "510300"

    def test_round_trip(self) -> None:
        cfg = SignalConfig(symbols=("600519", "000858"), capital=200_000.0)
        d = cfg.to_dict()
        assert d["symbols"] == ["600519", "000858"]
        cfg2 = SignalConfig.from_dict(d)
        assert cfg2.symbols == ("600519", "000858")
        assert cfg2.capital == 200_000.0

    def test_from_dict_ignores_unknown_keys(self) -> None:
        cfg = SignalConfig.from_dict({"universe": "hs300", "unknown": 42})
        assert cfg.symbols == DEFAULT_UNIVERSE
        assert not hasattr(cfg, "universe")
