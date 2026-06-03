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
        hs300_rs = MagicMock()
        hs300_rs.next.side_effect = [True, True, False]
        hs300_rs.get_row_data.side_effect = [
            ["2025-01-01", "sh.600000", "浦发银行"],
            ["2025-01-01", "sh.600519", "贵州茅台"],
        ]
        mock_bs.query_hs300_stocks.return_value = hs300_rs

        zz500_rs = MagicMock()
        zz500_rs.next.side_effect = [True, False]
        zz500_rs.get_row_data.side_effect = [
            ["2025-01-01", "sh.600000", "浦发银行"],
        ]
        mock_bs.query_zz500_stocks.return_value = zz500_rs

        result = _get_index_constituents()
        assert len(result) == 2
        assert result[0] == ("sh.600000", "浦发银行")


class TestStockScreener:
    @patch("qs.market.screener._get_ipo_date", return_value="2020-01-01")
    @patch("qs.market.screener._fetch_stock_features")
    @patch("qs.market.screener._get_index_constituents")
    @patch("qs.market.screener.bs")
    def test_basic_screening(
        self,
        mock_bs: MagicMock,
        mock_constituents: MagicMock,
        mock_features: MagicMock,
        mock_ipo: MagicMock,
    ) -> None:
        """基本筛选：价格 + 波动率 + 趋势斜率过滤。"""
        mock_constituents.return_value = [
            ("sh.600000", "浦发银行"),
            ("sh.600519", "贵州茅台"),
            ("sz.000001", "平安银行"),
        ]
        mock_features.side_effect = [
            {"close": 12.0, "avg_amount": 5e8, "volatility": 0.025, "trend_slope": 0.3},
            {"close": 1800.0, "avg_amount": 1e10, "volatility": 0.013, "trend_slope": -0.1},
            {"close": 10.0, "avg_amount": 1e6, "volatility": 0.030, "trend_slope": 0.5},
        ]

        screener = StockScreener(
            min_price=5.0,
            max_price=50.0,
            min_avg_amount=3e7,
            min_volatility=0.020,
            min_trend_slope=0.10,
        )
        candidates = screener.screen()

        assert len(candidates) == 1
        assert candidates[0].symbol == "600000"
        assert candidates[0].volatility == 0.025
        assert candidates[0].trend_slope == 0.3

    @patch("qs.market.screener._get_ipo_date", return_value="2020-01-01")
    @patch("qs.market.screener._fetch_stock_features")
    @patch("qs.market.screener._get_index_constituents")
    @patch("qs.market.screener.bs")
    def test_low_volatility_filtered(
        self,
        mock_bs: MagicMock,
        mock_constituents: MagicMock,
        mock_features: MagicMock,
        mock_ipo: MagicMock,
    ) -> None:
        """低波动率股票被过滤。"""
        mock_constituents.return_value = [("sh.600519", "贵州茅台")]
        mock_features.return_value = {
            "close": 15.0,
            "avg_amount": 5e8,
            "volatility": 0.012,
            "trend_slope": 0.2,
        }

        screener = StockScreener(min_volatility=0.020)
        candidates = screener.screen()
        assert len(candidates) == 0

    @patch("qs.market.screener._get_ipo_date", return_value="2020-01-01")
    @patch("qs.market.screener._fetch_stock_features")
    @patch("qs.market.screener._get_index_constituents")
    @patch("qs.market.screener.bs")
    def test_no_data_skipped(
        self,
        mock_bs: MagicMock,
        mock_constituents: MagicMock,
        mock_features: MagicMock,
        mock_ipo: MagicMock,
    ) -> None:
        """无数据的股票跳过。"""
        mock_constituents.return_value = [("sh.600000", "浦发银行")]
        mock_features.return_value = None

        screener = StockScreener()
        candidates = screener.screen()
        assert len(candidates) == 0

    @patch("qs.market.screener._get_ipo_date", return_value="2020-01-01")
    @patch("qs.market.screener._fetch_stock_features")
    @patch("qs.market.screener._get_index_constituents")
    @patch("qs.market.screener.bs")
    def test_sorted_by_trend_slope(
        self,
        mock_bs: MagicMock,
        mock_constituents: MagicMock,
        mock_features: MagicMock,
        mock_ipo: MagicMock,
    ) -> None:
        """结果按趋势斜率降序排列。"""
        mock_constituents.return_value = [
            ("sh.600000", "浦发银行"),
            ("sz.002475", "立讯精密"),
        ]
        mock_features.side_effect = [
            {"close": 12.0, "avg_amount": 5e8, "volatility": 0.025, "trend_slope": 0.2},
            {"close": 30.0, "avg_amount": 5e8, "volatility": 0.028, "trend_slope": 0.5},
        ]

        screener = StockScreener()
        candidates = screener.screen()
        assert len(candidates) == 2
        assert candidates[0].trend_slope > candidates[1].trend_slope
