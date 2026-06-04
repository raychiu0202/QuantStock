"""BatchDataLoader 批量下载测试。"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from qs.commons.types import Symbol
from qs.market.batch_loader import BatchDataLoader, BatchResult
from qs.market.types import Timeframe


class TestBatchResult:
    def test_success_rate(self) -> None:
        r = BatchResult(total=10, success=8, failed=2)
        assert r.success_rate == pytest.approx(0.8)

    def test_success_rate_zero_total(self) -> None:
        r = BatchResult()
        assert r.success_rate == 0.0

    def test_default_values(self) -> None:
        r = BatchResult()
        assert r.total == 0
        assert r.failures == []


class TestBatchDataLoader:
    def test_init_invalid_interval(self) -> None:
        with pytest.raises(ValueError, match="interval"):
            BatchDataLoader(interval=-1)

    def test_init_invalid_retries(self) -> None:
        with pytest.raises(ValueError, match="retries"):
            BatchDataLoader(retries=-1)

    @patch("qs.market.batch_loader.AkshareDataLoader")
    @patch("qs.market.batch_loader.StoragePath")
    def test_download_success(self, mock_paths_cls: MagicMock, mock_loader_cls: MagicMock) -> None:
        mock_paths = MagicMock()
        mock_paths.raw_parquet.return_value = Path("/tmp/test.parquet")
        mock_paths_cls.return_value = mock_paths

        mock_loader = MagicMock()
        mock_loader_cls.return_value = mock_loader

        loader = BatchDataLoader(interval=0, retries=0)
        result = loader.download(
            symbols=["600519", "000858"],
            timeframe=Timeframe.DAY,
            start_date="20240101",
            end_date="20241231",
            show_progress=False,
        )

        assert result.total == 2
        assert result.success == 2
        assert result.failed == 0

    @patch("qs.market.batch_loader.AkshareDataLoader")
    @patch("qs.market.batch_loader.StoragePath")
    def test_download_with_failure(
        self, mock_paths_cls: MagicMock, mock_loader_cls: MagicMock
    ) -> None:
        mock_paths = MagicMock()
        mock_paths.raw_parquet.return_value = Path("/tmp/test.parquet")
        mock_paths_cls.return_value = mock_paths

        mock_loader = MagicMock()
        mock_loader.download_and_store.side_effect = [
            RuntimeError("网络错误"),  # 第一只失败
            None,  # 第二只成功
        ]
        mock_loader_cls.return_value = mock_loader

        loader = BatchDataLoader(interval=0, retries=0)
        result = loader.download(
            symbols=["600519", "000858"],
            timeframe=Timeframe.DAY,
            start_date="20240101",
            end_date="20241231",
            show_progress=False,
        )

        assert result.total == 2
        assert result.success == 1
        assert result.failed == 1
        assert len(result.failures) == 1
        assert result.failures[0][0] == "600519"

    @patch("qs.market.batch_loader.AkshareDataLoader")
    @patch("qs.market.batch_loader.StoragePath")
    def test_download_with_retry(
        self, mock_paths_cls: MagicMock, mock_loader_cls: MagicMock
    ) -> None:
        mock_paths = MagicMock()
        mock_paths.raw_parquet.return_value = Path("/tmp/test.parquet")
        mock_paths_cls.return_value = mock_paths

        mock_loader = MagicMock()
        # 第一次失败，重试后成功
        mock_loader.download_and_store.side_effect = [
            RuntimeError("临时错误"),
            None,
        ]
        mock_loader_cls.return_value = mock_loader

        loader = BatchDataLoader(interval=0, retries=1)
        result = loader.download(
            symbols=["600519"],
            timeframe=Timeframe.DAY,
            start_date="20240101",
            end_date="20241231",
            show_progress=False,
        )

        assert result.success == 1
        assert result.failed == 0

    @patch("qs.market.batch_loader.AkshareDataLoader")
    @patch("qs.market.batch_loader.StoragePath")
    def test_download_accepts_symbol_type(
        self, mock_paths_cls: MagicMock, mock_loader_cls: MagicMock
    ) -> None:
        mock_paths = MagicMock()
        mock_paths.raw_parquet.return_value = Path("/tmp/test.parquet")
        mock_paths_cls.return_value = mock_paths

        mock_loader = MagicMock()
        mock_loader_cls.return_value = mock_loader

        loader = BatchDataLoader(interval=0)
        result = loader.download(
            symbols=[Symbol("600519")],
            timeframe=Timeframe.DAY,
            start_date="20240101",
            end_date="20241231",
            show_progress=False,
        )

        assert result.total == 1
        assert result.success == 1
