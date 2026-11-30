"""BaoStockDataLoader 单元测试。"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from qs.market.loaders.baostock_loader import (
    BaoStockDataLoader,
    _to_baostock_code,
)
from qs.market.types import Timeframe
from qs.storage.parquet_store import ParquetStore
from qs.storage.validator import DataValidator


def _raw_df() -> pd.DataFrame:
    """模拟 baostock 不复权返回的 DataFrame。"""
    return pd.DataFrame(
        {
            "date": ["2024-01-02", "2024-01-03", "2024-01-04"],
            "open": [10.0, 10.5, 10.2],
            "high": [10.5, 10.8, 10.6],
            "low": [9.8, 10.2, 10.0],
            "close": [10.2, 10.6, 10.4],
            "volume": [100000.0, 120000.0, 80000.0],
            "amount": [1e9, 1.2e9, 8e8],
        }
    )


def _hfq_df() -> pd.DataFrame:
    """模拟 baostock 后复权返回的 DataFrame。"""
    return pd.DataFrame(
        {
            "date": ["2024-01-02", "2024-01-03", "2024-01-04"],
            "open": [10.5, 11.025, 10.71],
            "high": [11.025, 11.34, 11.13],
            "low": [10.29, 10.71, 10.5],
            "close": [10.71, 11.13, 10.92],
            "volume": [100000.0, 120000.0, 80000.0],
            "amount": [1.05e9, 1.26e9, 8.4e8],
        }
    )


@pytest.fixture()
def store() -> ParquetStore:
    return ParquetStore()


@pytest.fixture()
def validator() -> DataValidator:
    return DataValidator()


@pytest.fixture()
def loader(store: ParquetStore, validator: DataValidator) -> BaoStockDataLoader:
    return BaoStockDataLoader(store=store, validator=validator)


class TestToBostockCode:
    def test_shanghai_stock(self) -> None:
        """6 开头的代码转为 sh. 格式。"""
        assert _to_baostock_code("600519") == "sh.600519"

    def test_shanghai_9_start(self) -> None:
        """9 开头的代码也转为 sh. 格式。"""
        assert _to_baostock_code("900901") == "sh.900901"

    def test_shenzhen_stock(self) -> None:
        """0/3 开头的代码转为 sz. 格式。"""
        assert _to_baostock_code("000001") == "sz.000001"

    def test_gem_stock(self) -> None:
        """3 开头（创业板）转为 sz. 格式。"""
        assert _to_baostock_code("300750") == "sz.300750"

    def test_shanghai_etf(self) -> None:
        """5 开头 ETF（51/56/58）转为 sh. 格式。"""
        assert _to_baostock_code("510300") == "sh.510300"
        assert _to_baostock_code("561100") == "sh.561100"
        assert _to_baostock_code("518880") == "sh.518880"

    def test_shenzhen_etf(self) -> None:
        """15/16 开头 ETF 转为 sz. 格式。"""
        assert _to_baostock_code("159740") == "sz.159740"
        assert _to_baostock_code("159869") == "sz.159869"


class TestDownload:
    @patch("qs.market.loaders.baostock_loader._query_k_data")
    @patch("qs.market.loaders.baostock_loader.bs")
    def test_returns_standard_dataframe(
        self,
        mock_bs: MagicMock,
        mock_query: MagicMock,
        loader: BaoStockDataLoader,
    ) -> None:
        """download 返回含 adjust_factor 列的 DataFrame。"""
        mock_query.side_effect = [_raw_df(), _hfq_df()]

        result = loader.download("000001", Timeframe.DAY, "20240102", "20240104")

        assert "adjust_factor" in result.columns
        assert len(result) == 3

    @patch("qs.market.loaders.baostock_loader._query_k_data")
    @patch("qs.market.loaders.baostock_loader.bs")
    def test_adjust_factor_calculation(
        self,
        mock_bs: MagicMock,
        mock_query: MagicMock,
        loader: BaoStockDataLoader,
    ) -> None:
        """adjust_factor = hfq_close / raw_close。"""
        mock_query.side_effect = [_raw_df(), _hfq_df()]

        result = loader.download("000001", Timeframe.DAY, "20240102", "20240104")

        factors = result["adjust_factor"].tolist()
        assert abs(factors[0] - 10.71 / 10.2) < 0.01
        assert abs(factors[1] - 11.13 / 10.6) < 0.01

    @patch("qs.market.loaders.baostock_loader._query_k_data")
    @patch("qs.market.loaders.baostock_loader.bs")
    def test_drops_suspended_rows(
        self,
        mock_bs: MagicMock,
        mock_query: MagicMock,
        loader: BaoStockDataLoader,
    ) -> None:
        """停牌（volume 为空或 0）的行被剔除。"""
        raw = _raw_df()
        hfq = _hfq_df()
        raw.loc[1, "volume"] = None
        raw.loc[2, "volume"] = 0.0
        mock_query.side_effect = [raw, hfq]

        result = loader.download("000001", Timeframe.DAY, "20240102", "20240104")

        assert len(result) == 1
        assert result["volume"].iloc[0] > 0

    @patch("qs.market.loaders.baostock_loader._query_k_data")
    @patch("qs.market.loaders.baostock_loader.bs")
    def test_empty_data_returns_empty(
        self,
        mock_bs: MagicMock,
        mock_query: MagicMock,
        loader: BaoStockDataLoader,
    ) -> None:
        """下载到空数据时返回空 DataFrame。"""
        mock_query.return_value = pd.DataFrame()

        result = loader.download("000001", Timeframe.DAY, "20240102", "20240104")

        assert result.empty

    @patch("qs.market.loaders.baostock_loader._query_k_data")
    @patch("qs.market.loaders.baostock_loader.bs")
    def test_network_error_raises_runtime(
        self,
        mock_bs: MagicMock,
        mock_query: MagicMock,
        loader: BaoStockDataLoader,
    ) -> None:
        """网络错误时抛 RuntimeError。"""
        mock_query.side_effect = ConnectionError("网络不可达")

        with pytest.raises(RuntimeError, match="baostock"):
            loader.download("000001", Timeframe.DAY, "20240102", "20240104")

    @patch("qs.market.loaders.baostock_loader._query_k_data")
    @patch("qs.market.loaders.baostock_loader.bs")
    def test_login_logout_called(
        self,
        mock_bs: MagicMock,
        mock_query: MagicMock,
        loader: BaoStockDataLoader,
    ) -> None:
        """download 调用 bs.login() 和 bs.logout()。"""
        mock_query.side_effect = [_raw_df(), _hfq_df()]

        loader.download("000001", Timeframe.DAY, "20240102", "20240104")

        mock_bs.login.assert_called_once()
        mock_bs.logout.assert_called_once()

    @patch("qs.market.loaders.baostock_loader._query_k_data")
    @patch("qs.market.loaders.baostock_loader.bs")
    def test_logout_called_on_error(
        self,
        mock_bs: MagicMock,
        mock_query: MagicMock,
        loader: BaoStockDataLoader,
    ) -> None:
        """即使出错也调用 bs.logout()（finally 块）。"""
        mock_query.side_effect = RuntimeError("test error")

        with pytest.raises(RuntimeError):
            loader.download("000001", Timeframe.DAY, "20240102", "20240104")

        mock_bs.logout.assert_called_once()


class TestDownloadAndStore:
    @patch("qs.market.loaders.baostock_loader._query_k_data")
    @patch("qs.market.loaders.baostock_loader.bs")
    def test_stores_to_file(
        self,
        mock_bs: MagicMock,
        mock_query: MagicMock,
        loader: BaoStockDataLoader,
        store: ParquetStore,
        tmp_path: Path,
    ) -> None:
        """download_and_store 成功时存储到文件。"""
        mock_query.side_effect = [_raw_df(), _hfq_df()]

        path = tmp_path / "000001_day.parquet"
        result = loader.download_and_store("000001", Timeframe.DAY, "20240102", "20240104", path)

        assert path.exists()
        assert len(result) == 3

    @patch("qs.market.loaders.baostock_loader._query_k_data")
    @patch("qs.market.loaders.baostock_loader.bs")
    def test_empty_data_raises(
        self,
        mock_bs: MagicMock,
        mock_query: MagicMock,
        loader: BaoStockDataLoader,
        tmp_path: Path,
    ) -> None:
        """空数据时 download_and_store 抛 ValueError。"""
        mock_query.return_value = pd.DataFrame()

        path = tmp_path / "empty.parquet"
        with pytest.raises(ValueError, match="未获取到数据"):
            loader.download_and_store("000001", Timeframe.DAY, "20240102", "20240104", path)

    @patch("qs.market.loaders.baostock_loader._query_k_data")
    @patch("qs.market.loaders.baostock_loader.bs")
    def test_validation_failure_raises(
        self,
        mock_bs: MagicMock,
        mock_query: MagicMock,
        loader: BaoStockDataLoader,
        tmp_path: Path,
    ) -> None:
        """校验失败时抛 ValueError。"""
        bad_df = _raw_df().copy()
        bad_df.loc[0, "close"] = -1.0
        mock_query.side_effect = [bad_df, _hfq_df()]

        path = tmp_path / "bad.parquet"
        with pytest.raises(ValueError, match="校验失败"):
            loader.download_and_store("000001", Timeframe.DAY, "20240102", "20240104", path)
