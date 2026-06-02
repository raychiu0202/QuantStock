"""T1.2.4: 共享类型单元测试。

参考：qs/specs/T1.2.4-spec.md §3
"""

from __future__ import annotations

import sys
from dataclasses import FrozenInstanceError

import pytest

from qs.commons.types import Lots, Money, Percentage, Symbol

# ============================================================
# Symbol（TS-1）
# ============================================================


class TestSymbol:
    def test_create_symbol(self) -> None:
        s: Symbol = Symbol("510300")
        assert s == "510300"


# ============================================================
# Percentage（TS-2）
# ============================================================


class TestPercentage:
    def test_create_percentage(self) -> None:
        p: Percentage = Percentage(0.03)
        assert p == 0.03


# ============================================================
# Lots（TS-3, TS-4, TS-12）
# ============================================================


class TestLots:
    def test_lots_to_shares(self) -> None:
        assert Lots(10).shares == 1000

    def test_lots_zero(self) -> None:
        assert Lots(0).shares == 0

    def test_lots_negative_raises(self) -> None:
        with pytest.raises(ValueError, match="负"):
            Lots(-1)

    def test_lots_frozen(self) -> None:
        lot = Lots(5)
        with pytest.raises(FrozenInstanceError):
            lot.value = 10  # type: ignore[misc]


# ============================================================
# Money（TS-5 ~ TS-11）
# ============================================================


class TestMoney:
    def test_create_money(self) -> None:
        m = Money(1000.0)
        assert m.amount == 1000.0

    def test_money_negative_raises(self) -> None:
        with pytest.raises(ValueError, match="负"):
            Money(-1.0)

    def test_money_zero(self) -> None:
        assert Money(0.0).amount == 0.0

    def test_add(self) -> None:
        assert (Money(100.0) + Money(200.0)) == Money(300.0)

    def test_sub(self) -> None:
        assert (Money(500.0) - Money(200.0)) == Money(300.0)

    def test_mul_int(self) -> None:
        assert Money(100.0) * 3 == Money(300.0)

    def test_mul_float(self) -> None:
        assert Money(100.0) * 0.5 == Money(50.0)

    def test_money_frozen(self) -> None:
        m = Money(100.0)
        with pytest.raises(FrozenInstanceError):
            m.amount = 999.0  # type: ignore[misc]

    def test_sub_result_cannot_be_negative(self) -> None:
        """减法结果为负时抛 ValueError（Money 不允许负值）。"""
        with pytest.raises(ValueError, match="负"):
            Money(100.0) - Money(200.0)

    def test_mul_negative_raises(self) -> None:
        """乘以负数时抛 ValueError。"""
        with pytest.raises(ValueError, match="负"):
            Money(100.0) * -1

    def test_eq_with_non_money_returns_not_implemented(self) -> None:
        """与非 Money 比较返回 NotImplemented（降级为 False）。"""
        assert Money(100.0).__eq__(42) is NotImplemented  # type: ignore[comparison-overlap]


# ============================================================
# 模块依赖（TS-13）
# ============================================================


class TestModuleDependencies:
    def test_types_module_does_not_import_business_modules(self) -> None:
        import pathlib

        mod = sys.modules.get("qs.commons.types")
        assert mod is not None
        source = pathlib.Path(mod.__file__).read_text(encoding="utf-8")

        forbidden = (
            "qs.market",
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
