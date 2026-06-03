"""qs/market/screener.py 单元测试。

mock baostock 网络调用，验证筛选逻辑。
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from qs.market.screener import (
    StockScreener,
    _baostock_code_to_symbol,
    _get_index_constituents,
)


class TestHelpers:
    def test_code_to_symbol(self) -> None:
        assert _baostock_code_to_symbol("sh.603986") == "603986"
        assert _baostock_code_to_symbol("sz.000001") == "000001"


class TestGetIndexConstituents:
    @patch("qs.market.screener.bs")
    def test_merges_hs300_and_zz500(self, mock_bs: MagicMock) -> None:
        """合并两个指数成分股并去重。"""
        # mock query_hs300_stocks
        hs300_rs = MagicMock()
        hs300_rs.next.side_effect = [True, True, False]
        hs300_rs.get_row_data.side_effect = [
            ["2025-01-01", "sh.600000", "浦发银行"],
            ["2025-01-01", "sh.600519", "贵州茅台"],
        ]
        mock_bs.query_hs300_stocks.return_value = hs300_rs

        # mock query_zz500_stocks
        zz500_rs = MagicMock()
        zz500_rs.next.side_effect = [True, False]
        # 重复的 sh.600000
        zz500_rs.get_row_data.side_effect = [
            ["2025-01-01", "sh.600000", "浦发银行"],
        ]
        mock_bs.query_zz500_stocks.return_value = zz500_rs

        result = _get_index_constituents()
        assert len(result) == 2  # sh.600000 去重
        assert result[0] == ("sh.600000", "浦发银行")


class TestStockScreener:
    @patch("qs.market.screener._get_ipo_date", return_value="2020-01-01")
    @patch("qs.market.screener._fetch_recent_data")
    @patch("qs.market.screener._get_index_constituents")
    @patch("qs.market.screener.bs")
    def test_basic_screening(
        self,
        mock_bs: MagicMock,
        mock_constituents: MagicMock,
        mock_recent: MagicMock,
        mock_ipo: MagicMock,
    ) -> None:
        """基本筛选：价格和成交额过滤。"""
        mock_constituents.return_value = [
            ("sh.600000", "浦发银行"),  # 价格 12, 成交额高 → 入选
            ("sh.600519", "贵州茅台"),  # 价格 1800 > 50 → 排除
            ("sz.000001", "平安银行"),  # 成交额低 → 排除
        ]
        mock_recent.side_effect = [
            (12.0, 5e8),  # 浦发银行
            (1800.0, 1e10),  # 贵州茅台
            (10.0, 1e6),  # 平安银行（成交额太低）
        ]

        screener = StockScreener(min_price=5.0, max_price=50.0, min_avg_amount=3e7)
        candidates = screener.screen()

        assert len(candidates) == 1
        assert candidates[0].symbol == "600000"
        assert candidates[0].name == "浦发银行"
        assert candidates[0].close == 12.0

    @patch("qs.market.screener._get_ipo_date", return_value="2020-01-01")
    @patch("qs.market.screener._fetch_recent_data")
    @patch("qs.market.screener._get_index_constituents")
    @patch("qs.market.screener.bs")
    def test_no_data_skipped(
        self,
        mock_bs: MagicMock,
        mock_constituents: MagicMock,
        mock_recent: MagicMock,
        mock_ipo: MagicMock,
    ) -> None:
        """无数据的股票跳过。"""
        mock_constituents.return_value = [
            ("sh.600000", "浦发银行"),
        ]
        mock_recent.return_value = None

        screener = StockScreener()
        candidates = screener.screen()
        assert len(candidates) == 0

    @patch("qs.market.screener._get_ipo_date", return_value="2020-01-01")
    @patch("qs.market.screener._fetch_recent_data")
    @patch("qs.market.screener._get_index_constituents")
    @patch("qs.market.screener.bs")
    def test_custom_price_range(
        self,
        mock_bs: MagicMock,
        mock_constituents: MagicMock,
        mock_recent: MagicMock,
        mock_ipo: MagicMock,
    ) -> None:
        """自定义价格范围。"""
        mock_constituents.return_value = [
            ("sh.603986", "兆易创新"),
        ]
        mock_recent.return_value = (100.0, 5e8)  # 100 元

        screener = StockScreener(min_price=50.0, max_price=200.0)
        candidates = screener.screen()
        assert len(candidates) == 1

        screener2 = StockScreener(min_price=5.0, max_price=50.0)
        candidates2 = screener2.screen()
        assert len(candidates2) == 0
