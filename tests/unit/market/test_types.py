"""T2.1.1: MarketData + Timeframe 单元测试。

参考：qs/specs/T2.1.1-spec.md
"""

from __future__ import annotations

import sys
from dataclasses import FrozenInstanceError
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe

SHANGHAI = ZoneInfo("Asia/Shanghai")


def _make_bar(**overrides: object) -> MarketData:
    """创建一根测试用 K 线，可覆盖任意字段。"""
    defaults = {
        "symbol": Symbol("510300"),
        "timestamp": datetime(2024, 1, 2, 9, 30, tzinfo=SHANGHAI),
        "timeframe": Timeframe.DAY,
        "open": 4.0,
        "high": 4.5,
        "low": 3.9,
        "close": 4.2,
        "volume": 1000000.0,
    }
    defaults.update(overrides)
    return MarketData(**defaults)  # type: ignore[arg-type]


class TestTimeframe:
    def test_day_value(self) -> None:
        assert Timeframe.DAY.value == "day"

    def test_week_value(self) -> None:
        assert Timeframe.WEEK.value == "week"

    def test_enum_members(self) -> None:
        assert set(Timeframe) == {Timeframe.DAY, Timeframe.WEEK}


class TestMarketDataCreation:
    def test_create_basic_bar(self) -> None:
        bar = _make_bar()
        assert bar.symbol == "510300"
        assert bar.close == 4.2
        assert bar.volume == 1000000.0

    def test_optional_fields_default_none(self) -> None:
        bar = _make_bar()
        assert bar.amount is None
        assert bar.adjusted_close is None

    def test_optional_fields_can_be_set(self) -> None:
        bar = _make_bar(amount=5e7, adjusted_close=4.15)
        assert bar.amount == 5e7
        assert bar.adjusted_close == 4.15


class TestMarketDataFrozen:
    def test_frozen_raises_on_mutation(self) -> None:
        bar = _make_bar()
        with pytest.raises(FrozenInstanceError):
            bar.close = 99.0  # type: ignore[misc]


class TestMarketDataValidation:
    def test_naive_timestamp_raises_type_error(self) -> None:
        with pytest.raises(TypeError, match="tzinfo|timezone|naive"):
            _make_bar(timestamp=datetime(2024, 1, 2, 9, 30))

    def test_high_less_than_low_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="high.*low|high.*小于.*low"):
            _make_bar(high=3.0, low=4.0)

    def test_negative_volume_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="volume|成交量"):
            _make_bar(volume=-1.0)


class TestModuleDependencies:
    def test_types_module_does_not_import_business_modules(self) -> None:
        mod = sys.modules.get("qs.market.types")
        assert mod is not None
        source = Path(mod.__file__).read_text(encoding="utf-8")

        forbidden = (
            "qs.storage",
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
