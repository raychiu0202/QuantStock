"""FactorEngine 测试。"""

from __future__ import annotations

import pandas as pd
import pytest

from qs.factor.base import Factor, FactorResult
from qs.factor.builtin.momentum import MomentumFactor
from qs.factor.builtin.technical import RSIFactor
from qs.factor.engine import FactorEngine


class _ConstFactor(Factor):
    """测试用常数因子。"""

    def __init__(self, name: str, value: float) -> None:
        self._name = name
        self._value = value

    @property
    def name(self) -> str:
        return self._name

    def compute(self, df: pd.DataFrame) -> FactorResult:
        return FactorResult(
            name=self._name,
            values=pd.Series(self._value, index=range(len(df))),
        )


@pytest.fixture()
def sample_df() -> pd.DataFrame:
    n = 30
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=n).strftime("%Y-%m-%d"),
            "open": [10.0] * n,
            "high": [10.5] * n,
            "low": [9.5] * n,
            "close": [10.0 + i * 0.1 for i in range(n)],
            "volume": [100000.0] * n,
        }
    )


class TestFactorEngine:
    def test_empty_engine(self, sample_df: pd.DataFrame) -> None:
        engine = FactorEngine()
        result = engine.compute(sample_df)
        assert len(result) == len(sample_df)
        assert "close" in result.columns

    def test_add_factor(self) -> None:
        engine = FactorEngine()
        f = _ConstFactor("test", 1.0)
        engine.add_factor(f)
        assert engine.factor_names == ["test"]

    def test_remove_factor(self) -> None:
        engine = FactorEngine([_ConstFactor("a", 1.0)])
        engine.remove_factor("a")
        assert engine.factor_names == []

    def test_remove_nonexistent(self) -> None:
        engine = FactorEngine()
        with pytest.raises(KeyError):
            engine.remove_factor("nope")

    def test_add_duplicate_replaces(self) -> None:
        engine = FactorEngine([_ConstFactor("x", 1.0)])
        engine.add_factor(_ConstFactor("x", 2.0))
        assert len(engine.factors) == 1

    def test_compute_merges_columns(self, sample_df: pd.DataFrame) -> None:
        engine = FactorEngine(
            [
                _ConstFactor("f1", 1.0),
                _ConstFactor("f2", 2.0),
            ]
        )
        result = engine.compute(sample_df)
        assert "close" in result.columns
        assert "f1" in result.columns
        assert "f2" in result.columns
        assert result["f1"].iloc[0] == pytest.approx(1.0)
        assert result["f2"].iloc[0] == pytest.approx(2.0)

    def test_compute_factors_only(self, sample_df: pd.DataFrame) -> None:
        engine = FactorEngine([_ConstFactor("f1", 1.0)])
        result = engine.compute_factors_only(sample_df)
        assert "f1" in result.columns
        assert "close" not in result.columns

    def test_compute_real_factors(self, sample_df: pd.DataFrame) -> None:
        engine = FactorEngine([MomentumFactor(5), RSIFactor(10)])
        result = engine.compute(sample_df)
        assert "momentum_5d" in result.columns
        assert "rsi_10d" in result.columns
        assert "close" in result.columns

    def test_factors_property_is_copy(self) -> None:
        f = _ConstFactor("x", 1.0)
        engine = FactorEngine([f])
        engine.factors.append(_ConstFactor("y", 2.0))
        assert len(engine.factors) == 1  # 原列表不受影响

    def test_factor_names_property(self) -> None:
        engine = FactorEngine([_ConstFactor("a", 1.0), _ConstFactor("b", 2.0)])
        assert engine.factor_names == ["a", "b"]
