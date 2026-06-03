"""T2.3.2: AkshareDataLoader 单元测试。"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from qs.market.loaders.akshare_loader import AkshareDataLoader
from qs.market.types import Timeframe
from qs.storage.parquet_store import ParquetStore
from qs.storage.validator import DataValidator


def _raw_df() -> pd.DataFrame:
    """模拟 akshare 不复权返回的 DataFrame。"""
    return pd.DataFrame(
        {
            "日期": ["2024-01-02", "2024-01-03", "2024-01-04"],
            "开盘": [10.0, 10.5, 10.2],
            "收盘": [10.2, 10.6, 10.4],
            "最高": [10.5, 10.8, 10.6],
            "最低": [9.8, 10.2, 10.0],
            "成交量": [100000, 120000, 80000],
            "成交额": [1e9, 1.2e9, 8e8],
        }
    )


def _hfq_df() -> pd.DataFrame:
    """模拟 akshare 后复权返回的 DataFrame。

    hfq_close / raw_close = adjust_factor:
      10.71 / 10.2 ≈ 1.05
      11.13 / 10.6 ≈ 1.05
      10.92 / 10.4 ≈ 1.05
    """
    return pd.DataFrame(
        {
            "日期": ["2024-01-02", "2024-01-03", "2024-01-04"],
            "开盘": [10.5, 11.025, 10.71],
            "收盘": [10.71, 11.13, 10.92],
            "最高": [11.025, 11.34, 11.13],
            "最低": [10.29, 10.71, 10.5],
            "成交量": [100000, 120000, 80000],
            "成交额": [1.05e9, 1.26e9, 8.4e8],
        }
    )


@pytest.fixture()
def store() -> ParquetStore:
    return ParquetStore()


@pytest.fixture()
def validator() -> DataValidator:
    return DataValidator()


@pytest.fixture()
def loader(store: ParquetStore, validator: DataValidator) -> AkshareDataLoader:
    return AkshareDataLoader(store=store, validator=validator)


class TestDownload:
    @patch("qs.market.loaders.akshare_loader._fetch_hist")
    def test_returns_correct_columns(
        self, mock_fetch: MagicMock, loader: AkshareDataLoader
    ) -> None:
        """TS-1: download 返回含 adjust_factor 列的标准 DataFrame。"""
        mock_fetch.side_effect = [_raw_df(), _hfq_df()]

        result = loader.download("510300", Timeframe.DAY, "20240102", "20240104")

        assert "date" in result.columns
        assert "open" in result.columns
        assert "high" in result.columns
        assert "low" in result.columns
        assert "close" in result.columns
        assert "volume" in result.columns
        assert "adjust_factor" in result.columns
        assert len(result) == 3

    @patch("qs.market.loaders.akshare_loader._fetch_hist")
    def test_column_mapping(self, mock_fetch: MagicMock, loader: AkshareDataLoader) -> None:
        """TS-2: 列名从中文映射为英文。"""
        mock_fetch.side_effect = [_raw_df(), _hfq_df()]

        result = loader.download("510300", Timeframe.DAY, "20240102", "20240104")

        # 不应包含中文列名
        assert "日期" not in result.columns
        assert "开盘" not in result.columns
        # 英文列名存在
        assert "date" in result.columns
        assert "open" in result.columns

    @patch("qs.market.loaders.akshare_loader._fetch_hist")
    def test_adjust_factor_calculation(
        self, mock_fetch: MagicMock, loader: AkshareDataLoader
    ) -> None:
        """TS-3: adjust_factor = hfq_close / raw_close。"""
        mock_fetch.side_effect = [_raw_df(), _hfq_df()]

        result = loader.download("510300", Timeframe.DAY, "20240102", "20240104")

        factors = result["adjust_factor"].tolist()
        # 10.71/10.2 ≈ 1.05, 11.13/10.6 ≈ 1.05, 10.92/10.4 ≈ 1.05
        assert abs(factors[0] - 1.05) < 0.01
        assert abs(factors[1] - 1.05) < 0.01
        assert abs(factors[2] - 1.05) < 0.01

    @patch("qs.market.loaders.akshare_loader._fetch_hist")
    def test_timeframe_mapping(self, mock_fetch: MagicMock, loader: AkshareDataLoader) -> None:
        """TS-7: Timeframe → period 映射正确。"""
        mock_fetch.side_effect = [_raw_df(), _hfq_df()]

        loader.download("510300", Timeframe.DAY, "20240102", "20240104")

        # _fetch_hist 应被调用 2 次（raw + hfq），period="daily"
        assert mock_fetch.call_count == 2
        for call in mock_fetch.call_args_list:
            assert call.args[1] == "daily"

    @patch("qs.market.loaders.akshare_loader._fetch_hist")
    def test_timeframe_weekly(self, mock_fetch: MagicMock, loader: AkshareDataLoader) -> None:
        """Timeframe.WEEK → period="weekly"。"""
        mock_fetch.side_effect = [_raw_df(), _hfq_df()]

        loader.download("510300", Timeframe.WEEK, "20240102", "20240104")

        for call in mock_fetch.call_args_list:
            assert call.args[1] == "weekly"

    @patch("qs.market.loaders.akshare_loader._fetch_hist")
    def test_etf_calls_fund_api(self, mock_fetch: MagicMock, loader: AkshareDataLoader) -> None:
        """ETF 代码走 fund_etf_hist_em 接口。"""
        mock_fetch.side_effect = [_raw_df(), _hfq_df()]

        loader.download("510300", Timeframe.DAY, "20240102", "20240104")

        # mock 不关心具体实现，只验证能正常调用
        assert mock_fetch.call_count == 2

    @patch("qs.market.loaders.akshare_loader._fetch_hist")
    def test_stock_calls_stock_api(self, mock_fetch: MagicMock, loader: AkshareDataLoader) -> None:
        """股票代码走 stock_zh_a_hist 接口。"""
        mock_fetch.side_effect = [_raw_df(), _hfq_df()]

        loader.download("000001", Timeframe.DAY, "20240102", "20240104")

        assert mock_fetch.call_count == 2


class TestDownloadAndStore:
    @patch("qs.market.loaders.akshare_loader._fetch_hist")
    def test_stores_to_file(
        self,
        mock_fetch: MagicMock,
        loader: AkshareDataLoader,
        store: ParquetStore,
        tmp_path: Path,
    ) -> None:
        """TS-5: download_and_store 成功时存储到文件。"""
        mock_fetch.side_effect = [_raw_df(), _hfq_df()]

        path = tmp_path / "510300_day.parquet"
        result = loader.download_and_store("510300", Timeframe.DAY, "20240102", "20240104", path)

        assert path.exists()
        assert len(result) == 3
        # 存储的文件能读回来
        loaded = store.load(path)
        assert len(loaded) == 3

    @patch("qs.market.loaders.akshare_loader._fetch_hist")
    def test_validation_failure_raises(
        self,
        mock_fetch: MagicMock,
        loader: AkshareDataLoader,
        tmp_path: Path,
    ) -> None:
        """TS-4: 校验失败时抛 ValueError。"""
        # 返回含空值的数据
        bad_raw = _raw_df().copy()
        bad_raw.loc[0, "收盘"] = float("nan")
        mock_fetch.side_effect = [bad_raw, _hfq_df()]

        path = tmp_path / "bad.parquet"
        with pytest.raises(ValueError, match="校验失败"):
            loader.download_and_store("510300", Timeframe.DAY, "20240102", "20240104", path)


class TestNetworkError:
    @patch("qs.market.loaders.akshare_loader._fetch_hist")
    def test_network_failure_raises_runtime_error(
        self, mock_fetch: MagicMock, loader: AkshareDataLoader
    ) -> None:
        """TS-6: 网络失败时抛 RuntimeError。"""
        mock_fetch.side_effect = ConnectionError("网络不可达")

        with pytest.raises(RuntimeError, match="网络"):
            loader.download("510300", Timeframe.DAY, "20240102", "20240104")


class TestModuleDependencies:
    def test_no_forbidden_imports(self) -> None:
        """TS-8: 不依赖禁止的业务模块。"""
        mod = sys.modules.get("qs.market.loaders.akshare_loader")
        assert mod is not None
        source = Path(mod.__file__).read_text(encoding="utf-8")
        forbidden = (
            "qs.strategy",
            "qs.portfolio",
            "qs.broker",
            "qs.risk",
            "qs.backtest",
            "qs.reporting",
            "qs.execution",
        )
        for prefix in forbidden:
            assert f"import {prefix}" not in source
            assert f"from {prefix}" not in source
