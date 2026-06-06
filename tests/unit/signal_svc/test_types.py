"""信号数据类型测试。"""

from __future__ import annotations

from qs.signal.types import (
    BuySignal,
    DailySignalReport,
    Holding,
    HoldingStatus,
    SellSignal,
    SignalConfig,
)


class TestHolding:
    def test_create(self) -> None:
        h = Holding(symbol="600519", entry_price=1800.0, quantity=100, entry_date="2026-01-15")
        assert h.symbol == "600519"
        assert h.entry_price == 1800.0
        assert h.quantity == 100
        assert h.entry_date == "2026-01-15"

    def test_frozen(self) -> None:
        h = Holding(symbol="600519", entry_price=1800.0, quantity=100, entry_date="2026-01-15")
        attempted = False
        try:
            h.symbol = "000001"  # type: ignore[misc]
        except AttributeError:
            attempted = True
        assert attempted


class TestBuySignal:
    def test_create(self) -> None:
        s = BuySignal(
            symbol="000858",
            name="五粮液",
            score=0.72,
            rank=3,
            reason="ML评分排名#3",
            suggested_quantity=300,
            suggested_price=128.5,
            stop_loss_price=120.5,
            position_pct=0.15,
        )
        assert s.symbol == "000858"
        assert s.score == 0.72
        assert s.rank == 3


class TestSellSignal:
    def test_create(self) -> None:
        s = SellSignal(
            symbol="600519",
            name="贵州茅台",
            reason="跌破移动止损线",
            quantity=100,
            current_price=1780.0,
            entry_price=1800.0,
            pnl_pct=-0.011,
        )
        assert s.symbol == "600519"
        assert s.pnl_pct == -0.011


class TestHoldingStatus:
    def test_safe(self) -> None:
        s = HoldingStatus(
            symbol="601318",
            name="中国平安",
            entry_price=48.30,
            current_price=52.30,
            pnl_pct=0.082,
            stop_loss_price=46.0,
            status="safe",
        )
        assert s.status == "safe"

    def test_danger(self) -> None:
        s = HoldingStatus(
            symbol="000001",
            name="平安银行",
            entry_price=12.0,
            current_price=11.6,
            pnl_pct=-0.033,
            stop_loss_price=11.4,
            status="danger",
        )
        assert s.status == "danger"


class TestDailySignalReport:
    def test_empty_report(self) -> None:
        r = DailySignalReport(
            date="2026-06-06",
            market_regime="ranging",
            suggested_position_pct=0.3,
            buy_signals=[],
            sell_signals=[],
            holdings_status=[],
        )
        assert r.date == "2026-06-06"
        assert r.market_regime == "ranging"
        assert len(r.buy_signals) == 0

    def test_with_signals(self) -> None:
        buy = BuySignal(
            symbol="000858",
            name="",
            score=0.5,
            rank=1,
            reason="test",
            suggested_quantity=100,
            suggested_price=100.0,
            stop_loss_price=95.0,
            position_pct=0.1,
        )
        r = DailySignalReport(
            date="2026-06-06",
            market_regime="bullish",
            suggested_position_pct=0.8,
            buy_signals=[buy],
            sell_signals=[],
            holdings_status=[],
        )
        assert len(r.buy_signals) == 1
        assert r.buy_signals[0].symbol == "000858"


class TestSignalConfig:
    def test_defaults(self) -> None:
        cfg = SignalConfig()
        assert cfg.universe == "hs300"
        assert cfg.n_stocks == 5
        assert cfg.stop_loss_pct == 0.05

    def test_round_trip(self) -> None:
        cfg = SignalConfig(universe="zz500", n_stocks=10)
        d = cfg.to_dict()
        cfg2 = SignalConfig.from_dict(d)
        assert cfg2.universe == "zz500"
        assert cfg2.n_stocks == 10

    def test_from_dict_ignores_unknown_keys(self) -> None:
        cfg = SignalConfig.from_dict({"universe": "hs300", "unknown": 42})
        assert cfg.universe == "hs300"
        assert not hasattr(cfg, "unknown")
