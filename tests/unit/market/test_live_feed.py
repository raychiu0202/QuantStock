"""LiveFeed 单元测试。"""

from unittest.mock import MagicMock, patch

from qs.market.live_feed import LiveFeed, LiveQuote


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
