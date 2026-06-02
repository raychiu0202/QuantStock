"""T2.2.1: StoragePath 路径约定工具单元测试。"""

from __future__ import annotations

import sys
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from qs.commons.types import Symbol
from qs.storage.paths import StoragePath


class TestDirectories:
    def test_raw_dir(self) -> None:
        sp = StoragePath(Path("/data"))
        assert sp.raw_dir == Path("/data/raw")

    def test_adjusted_dir(self) -> None:
        sp = StoragePath(Path("/data"))
        assert sp.adjusted_dir == Path("/data/adjusted")

    def test_reports_dir(self) -> None:
        sp = StoragePath(Path("/data"))
        assert sp.reports_dir == Path("/data/reports")


class TestParquetPaths:
    def test_raw_parquet_day(self) -> None:
        sp = StoragePath(Path("/data"))
        result = sp.raw_parquet(Symbol("510300"), "day")
        assert result == Path("/data/raw/510300_day.parquet")

    def test_raw_parquet_week(self) -> None:
        sp = StoragePath(Path("/data"))
        result = sp.raw_parquet(Symbol("000001"), "week")
        assert result == Path("/data/raw/000001_week.parquet")

    def test_adjusted_parquet(self) -> None:
        sp = StoragePath(Path("/data"))
        result = sp.adjusted_parquet(Symbol("510300"), "day")
        assert result == Path("/data/adjusted/510300_day.parquet")


class TestDefaultBaseDir:
    def test_default_is_dot_data(self) -> None:
        sp = StoragePath()
        assert sp.base_dir == Path("./data")


class TestFrozen:
    def test_frozen(self) -> None:
        sp = StoragePath(Path("/data"))
        with pytest.raises(FrozenInstanceError):
            sp.base_dir = Path("/other")  # type: ignore[misc]


class TestModuleDependencies:
    def test_no_business_module_imports(self) -> None:
        mod = sys.modules.get("qs.storage.paths")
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
