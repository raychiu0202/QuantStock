"""FactorStore + StoragePath 扩展测试。"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from qs.commons.types import Symbol
from qs.factor.store import FactorStore
from qs.storage.paths import StoragePath


@pytest.fixture()
def store(tmp_path: Path) -> FactorStore:
    return FactorStore(base_dir=tmp_path / "factors")


@pytest.fixture()
def factor_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": ["2024-01-02", "2024-01-03", "2024-01-04"],
            "momentum_20d": [0.01, 0.02, 0.03],
            "rsi_14d": [55.0, 60.0, 65.0],
        }
    )


class TestFactorStore:
    def test_save_creates_file(self, store: FactorStore, factor_df: pd.DataFrame) -> None:
        path = store.save(factor_df, Symbol("600519"), "day")
        assert path.exists()
        assert "600519_day_factors.parquet" in path.name

    def test_save_creates_dir(self, tmp_path: Path, factor_df: pd.DataFrame) -> None:
        store = FactorStore(base_dir=tmp_path / "new_dir" / "factors")
        path = store.save(factor_df, Symbol("600519"), "day")
        assert path.exists()

    def test_load_roundtrip(self, store: FactorStore, factor_df: pd.DataFrame) -> None:
        store.save(factor_df, Symbol("600519"), "day")
        loaded = store.load(Symbol("600519"), "day")
        pd.testing.assert_frame_equal(loaded, factor_df)

    def test_load_not_found(self, store: FactorStore) -> None:
        with pytest.raises(FileNotFoundError):
            store.load(Symbol("999999"), "day")

    def test_exists(self, store: FactorStore, factor_df: pd.DataFrame) -> None:
        assert not store.exists(Symbol("600519"), "day")
        store.save(factor_df, Symbol("600519"), "day")
        assert store.exists(Symbol("600519"), "day")

    def test_base_dir(self, tmp_path: Path) -> None:
        store = FactorStore(base_dir=tmp_path / "factors")
        assert store.base_dir == tmp_path / "factors"


class TestStoragePathExtension:
    def test_factors_dir(self) -> None:
        sp = StoragePath(base_dir=Path("./data"))
        assert sp.factors_dir == Path("./data/factors")

    def test_factor_parquet(self) -> None:
        sp = StoragePath(base_dir=Path("./data"))
        path = sp.factor_parquet(Symbol("600519"), "day")
        assert path == Path("./data/factors/600519_day_factors.parquet")
