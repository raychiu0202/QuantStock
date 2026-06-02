"""T2.2.2: ParquetStore 单元测试。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

from qs.storage.parquet_store import ParquetStore


@pytest.fixture()
def store() -> ParquetStore:
    return ParquetStore()


def _sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "symbol": ["510300", "510300", "000001"],
            "close": [4.0, 4.2, 10.5],
            "volume": [1000000.0, 1200000.0, 500000.0],
        }
    )


class TestSaveLoad:
    def test_roundtrip(self, store: ParquetStore, tmp_path: Path) -> None:
        """TS-1: save + load 数据一致。"""
        df = _sample_df()
        path = tmp_path / "test.parquet"
        store.save(df, path)
        loaded = store.load(path)
        pd.testing.assert_frame_equal(df, loaded)

    def test_save_creates_parent_dirs(self, store: ParquetStore, tmp_path: Path) -> None:
        """TS-2: save 自动创建不存在的父目录。"""
        df = _sample_df()
        path = tmp_path / "a" / "b" / "test.parquet"
        store.save(df, path)
        assert path.exists()

    def test_load_missing_file_raises(self, store: ParquetStore, tmp_path: Path) -> None:
        """TS-3: 读取不存在的文件抛 FileNotFoundError。"""
        with pytest.raises(FileNotFoundError, match="不存在"):
            store.load(tmp_path / "missing.parquet")

    def test_load_corrupt_file_raises(self, store: ParquetStore, tmp_path: Path) -> None:
        """TS-4: 损坏文件抛异常。"""
        corrupt = tmp_path / "bad.parquet"
        corrupt.write_bytes(b"NOT A PARQUET FILE")
        with pytest.raises((ValueError, OSError, RuntimeError)):
            store.load(corrupt)


class TestExists:
    def test_exists_true(self, store: ParquetStore, tmp_path: Path) -> None:
        df = _sample_df()
        path = tmp_path / "test.parquet"
        store.save(df, path)
        assert store.exists(path)

    def test_exists_false(self, store: ParquetStore, tmp_path: Path) -> None:
        assert not store.exists(tmp_path / "missing.parquet")


class TestDataTypes:
    def test_preserves_datetime_column(self, store: ParquetStore, tmp_path: Path) -> None:
        """TS-6: datetime 列类型保留。"""
        df = pd.DataFrame({"ts": pd.to_datetime(["2024-01-01", "2024-01-02"]), "val": [1.0, 2.0]})
        path = tmp_path / "dt.parquet"
        store.save(df, path)
        loaded = store.load(path)
        assert pd.api.types.is_datetime64_any_dtype(loaded["ts"])

    def test_empty_dataframe(self, store: ParquetStore, tmp_path: Path) -> None:
        """TS-7: 空 DataFrame 能存取。"""
        df = pd.DataFrame({"a": pd.Series(dtype="float64")})
        path = tmp_path / "empty.parquet"
        store.save(df, path)
        loaded = store.load(path)
        assert len(loaded) == 0
        assert list(loaded.columns) == ["a"]


class TestModuleDependencies:
    def test_no_business_module_imports(self) -> None:
        mod = sys.modules.get("qs.storage.parquet_store")
        assert mod is not None
        source = Path(mod.__file__).read_text(encoding="utf-8")
        forbidden = (
            "qs.market",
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
