"""PaperEngine 单元测试。"""

from unittest.mock import MagicMock, patch

from qs.simulation.paper_engine import PaperEngine, PaperSignal


class TestPaperSignal:
    """PaperSignal 数据类测试。"""

    def test_frozen(self) -> None:
        from datetime import datetime

        sig = PaperSignal(
            symbol="600549",
            strategy="BR",
            direction="buy",
            quantity=100,
            reason="test",
            price=10.0,
            timestamp=datetime(2025, 1, 1),
            scanned_at=datetime(2025, 1, 1),
        )
        assert sig.symbol == "600549"
        assert sig.direction == "buy"


class TestPaperEngine:
    """PaperEngine 核心逻辑测试。"""

    def test_init(self) -> None:
        engine = PaperEngine(lambda: None, "test")
        assert engine._strategy_name == "test"

    def test_scan_symbol_no_data(self) -> None:
        """不存在的标的返回空列表。"""

        def factory() -> MagicMock:
            return MagicMock()

        engine = PaperEngine(factory, "test")
        result = engine.scan_symbol("999999", "2023-01-01", "2025-12-31")
        assert result == []

    @patch("qs.simulation.paper_engine.ParquetDataFeed")
    @patch("qs.simulation.paper_engine.ParquetStore")
    @patch("qs.simulation.paper_engine.StoragePath")
    def test_scan_symbol_with_signal(
        self, mock_paths: MagicMock, mock_store: MagicMock, mock_feed_cls: MagicMock
    ) -> None:
        """策略产生信号时正确捕获。"""
        from datetime import datetime
        from zoneinfo import ZoneInfo

        from qs.commons.signal import Signal
        from qs.commons.types import Symbol
        from qs.market.types import MarketData, Timeframe

        tz = ZoneInfo("Asia/Shanghai")

        # Mock data path
        mock_path = MagicMock()
        mock_path.exists.return_value = True
        mock_paths_inst = MagicMock()
        mock_paths_inst.raw_parquet.return_value = mock_path
        mock_paths.return_value = mock_paths_inst

        # Mock bars
        bar = MarketData(
            timestamp=datetime(2025, 6, 1, tzinfo=tz),
            symbol=Symbol("600549"),
            timeframe=Timeframe.DAY,
            open=10.0,
            high=10.5,
            low=9.5,
            close=10.2,
            volume=1000,
        )
        mock_feed = MagicMock()
        mock_feed.__iter__ = MagicMock(return_value=iter([bar]))
        mock_feed_cls.return_value = mock_feed

        # Mock strategy
        mock_strat = MagicMock()
        mock_strat.drain_signals.return_value = [
            Signal(
                timestamp=datetime(2025, 6, 1, tzinfo=tz),
                symbol=Symbol("600549"),
                direction="long",
                quantity=500,
                reason="test buy",
            )
        ]

        engine = PaperEngine(lambda: mock_strat, "test")
        signals = engine.scan_symbol("600549", "2023-01-01", "2026-01-01")

        assert len(signals) == 1
        assert signals[0].symbol == "600549"
        assert signals[0].direction == "buy"
        assert signals[0].quantity == 500
        assert signals[0].reason == "test buy"

    @patch("qs.simulation.paper_engine.ParquetDataFeed")
    @patch("qs.simulation.paper_engine.ParquetStore")
    @patch("qs.simulation.paper_engine.StoragePath")
    def test_scan_symbol_sell_signal(
        self, mock_paths: MagicMock, mock_store: MagicMock, mock_feed_cls: MagicMock
    ) -> None:
        """卖出信号正确转换。"""
        from datetime import datetime
        from zoneinfo import ZoneInfo

        from qs.commons.signal import Signal
        from qs.commons.types import Symbol
        from qs.market.types import MarketData, Timeframe

        tz = ZoneInfo("Asia/Shanghai")

        mock_path = MagicMock()
        mock_path.exists.return_value = True
        mock_paths_inst = MagicMock()
        mock_paths_inst.raw_parquet.return_value = mock_path
        mock_paths.return_value = mock_paths_inst

        bar = MarketData(
            timestamp=datetime(2025, 6, 1, tzinfo=tz),
            symbol=Symbol("600549"),
            timeframe=Timeframe.DAY,
            open=10.0,
            high=10.5,
            low=9.5,
            close=10.2,
            volume=1000,
        )
        mock_feed = MagicMock()
        mock_feed.__iter__ = MagicMock(return_value=iter([bar]))
        mock_feed_cls.return_value = mock_feed

        mock_strat = MagicMock()
        mock_strat.drain_signals.return_value = [
            Signal(
                timestamp=datetime(2025, 6, 1, tzinfo=tz),
                symbol=Symbol("600549"),
                direction="long",
                quantity=-200,
                reason="stop loss",
            )
        ]

        engine = PaperEngine(lambda: mock_strat, "test")
        signals = engine.scan_symbol("600549", "2023-01-01", "2026-01-01")

        assert len(signals) == 1
        assert signals[0].direction == "sell"
        assert signals[0].quantity == 200


class TestScanBars:
    """scan_bars() 直接传入 bars 测试。"""

    def test_scan_bars_empty(self) -> None:
        """空 bars 返回空列表。"""
        engine = PaperEngine(lambda: MagicMock(), "test")
        assert engine.scan_bars([]) == []

    def test_scan_bars_with_signal(self) -> None:
        """scan_bars 正确捕获最后一根 bar 的信号。"""
        from datetime import datetime
        from zoneinfo import ZoneInfo

        from qs.commons.signal import Signal
        from qs.commons.types import Symbol
        from qs.market.types import MarketData, Timeframe

        tz = ZoneInfo("Asia/Shanghai")
        bars = [
            MarketData(
                timestamp=datetime(2025, 6, 1, tzinfo=tz),
                symbol=Symbol("600519"),
                timeframe=Timeframe.DAY,
                open=10.0,
                high=10.5,
                low=9.5,
                close=10.2,
                volume=1000,
            ),
            MarketData(
                timestamp=datetime(2025, 6, 2, tzinfo=tz),
                symbol=Symbol("600519"),
                timeframe=Timeframe.DAY,
                open=10.2,
                high=10.6,
                low=9.8,
                close=10.5,
                volume=2000,
            ),
        ]

        mock_strat = MagicMock()

        # 只在最后一根 bar 产生信号
        def drain():
            if mock_strat._current_bar is bars[-1]:
                return [
                    Signal(
                        timestamp=bars[-1].timestamp,
                        symbol=Symbol("600519"),
                        direction="long",
                        quantity=100,
                        reason="scan_bars test",
                    )
                ]
            return []

        mock_strat.drain_signals.side_effect = drain

        engine = PaperEngine(lambda: mock_strat, "scan_bars_test")
        signals = engine.scan_bars(bars)

        assert len(signals) == 1
        assert signals[0].symbol == "600519"
        assert signals[0].direction == "buy"
        assert signals[0].reason == "scan_bars test"
        assert signals[0].price == 10.5

    def test_scan_bars_no_signal(self) -> None:
        """无信号时返回空列表。"""
        from datetime import datetime
        from zoneinfo import ZoneInfo

        from qs.commons.types import Symbol
        from qs.market.types import MarketData, Timeframe

        tz = ZoneInfo("Asia/Shanghai")
        bars = [
            MarketData(
                timestamp=datetime(2025, 6, 1, tzinfo=tz),
                symbol=Symbol("600519"),
                timeframe=Timeframe.DAY,
                open=10.0,
                high=10.5,
                low=9.5,
                close=10.2,
                volume=1000,
            ),
        ]

        mock_strat = MagicMock()
        mock_strat.drain_signals.return_value = []

        engine = PaperEngine(lambda: mock_strat, "test")
        signals = engine.scan_bars(bars)

        assert signals == []
