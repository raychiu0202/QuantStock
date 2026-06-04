"""LiveFeed + LiveDataFeed 单元测试。"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from qs.commons.types import Symbol
from qs.market.live_feed import LiveDataFeed, LiveFeed, LiveQuote
from qs.market.types import Timeframe


class TestLiveQuote:
    """LiveQuote dataclass 测试。"""

    def test_create(self) -> None:
        q = LiveQuote(
            symbol="600549",
            name="测试",
            open=10.0,
            high=10.5,
            low=9.5,
            close=10.2,
            volume=1000000,
            amount=10000000,
            timestamp="2025-06-03 15:00:00",
        )
        assert q.symbol == "600549"
        assert q.close == 10.2


class TestLiveFeed:
    """LiveFeed 核心逻辑测试。"""

    def test_to_baostock_code_sh(self) -> None:
        feed = LiveFeed()
        assert feed._to_baostock_code("600549") == "sh.600549"
        assert feed._to_baostock_code("510300") == "sh.510300"

    def test_to_baostock_code_sz(self) -> None:
        feed = LiveFeed()
        assert feed._to_baostock_code("000858") == "sz.000858"
        assert feed._to_baostock_code("002558") == "sz.002558"

    def test_get_quote_no_data(self) -> None:
        feed = LiveFeed()
        mock_bs = MagicMock()
        mock_rs = MagicMock()
        mock_rs.error_code = "0"
        mock_rs.next.return_value = False
        mock_bs.query_history_k_data_plus.return_value = mock_rs
        mock_bs.login.return_value = None

        with patch.dict("sys.modules", {"baostock": mock_bs}):
            result = feed.get_quote("999999")
        assert result is None


class TestLiveDataFeed:
    """LiveDataFeed 测试。"""

    def test_latest_returns_market_data(self) -> None:
        """latest() 返回 MarketData 对象。"""
        quote = LiveQuote(
            symbol="600519",
            name="",
            open=10.0,
            high=10.5,
            low=9.5,
            close=10.2,
            volume=1000000,
            amount=10000000,
            timestamp="2025-06-03 15:00:00",
        )

        feed = LiveDataFeed(Symbol("600519"))
        with patch.object(feed._feed, "get_quote", return_value=quote):
            bar = feed.latest()

        assert bar is not None
        assert bar.symbol == Symbol("600519")
        assert bar.close == 10.2
        assert bar.timeframe == Timeframe.DAY

    def test_latest_returns_none_on_failure(self) -> None:
        """latest() 获取失败时返回 None。"""
        feed = LiveDataFeed(Symbol("600519"))
        with patch.object(feed._feed, "get_quote", return_value=None):
            bar = feed.latest()
        assert bar is None

    def test_iterator_yields_on_date_change(self) -> None:
        """迭代器在日期变化时 yield 新 bar。"""
        quotes = [
            LiveQuote(
                symbol="600519",
                name="",
                open=10.0,
                high=10.5,
                low=9.5,
                close=10.2,
                volume=1000000,
                amount=10000000,
                timestamp="2025-06-03 15:00:00",
            ),
            LiveQuote(
                symbol="600519",
                name="",
                open=10.2,
                high=10.6,
                low=9.8,
                close=10.5,
                volume=2000000,
                amount=20000000,
                timestamp="2025-06-04 15:00:00",
            ),
        ]

        feed = LiveDataFeed(Symbol("600519"))
        # 模拟 get_quote 依次返回两个不同日期的 quote
        call_count = [0]

        def fake_get_quote(symbol: str):
            idx = min(call_count[0], len(quotes) - 1)
            call_count[0] += 1
            # 第二次之后抛异常以停止迭代
            if call_count[0] > 2:
                raise RuntimeError("stop")
            return quotes[idx]

        with (
            patch.object(feed._feed, "get_quote", side_effect=fake_get_quote),
            patch("time.sleep"),
        ):
            bars = list(feed)

        assert len(bars) == 2
        assert bars[0].close == 10.2
        assert bars[1].close == 10.5

    def test_iterator_stops_on_exception(self) -> None:
        """迭代器在异常时停止。"""
        feed = LiveDataFeed(Symbol("600519"))
        with (
            patch.object(feed._feed, "get_quote", side_effect=RuntimeError("network")),
            patch("time.sleep"),
        ):
            bars = list(feed)
        assert len(bars) == 0

    def test_close_delegates(self) -> None:
        """close() 委托给底层 LiveFeed。"""
        feed = LiveDataFeed(Symbol("600519"))
        with patch.object(feed._feed, "close") as mock_close:
            feed.close()
        mock_close.assert_called_once()
