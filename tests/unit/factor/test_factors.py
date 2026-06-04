"""Factor 基类 + FactorResult 测试。"""

from __future__ import annotations

import pandas as pd
import pytest

from qs.factor.base import Factor, FactorResult


class _DoubleClose(Factor):
    """测试用因子：返回 2 × close。"""

    @property
    def name(self) -> str:
        return "double_close"

    def compute(self, df: pd.DataFrame) -> FactorResult:
        return FactorResult(name=self.name, values=df["close"] * 2)


@pytest.fixture()
def sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": ["2024-01-02", "2024-01-03", "2024-01-04"],
            "open": [10.0, 11.0, 12.0],
            "high": [10.5, 11.5, 12.5],
            "low": [9.5, 10.5, 11.5],
            "close": [10.0, 11.0, 12.0],
            "volume": [100000.0, 110000.0, 120000.0],
        }
    )


class TestFactorResult:
    def test_to_frame(self) -> None:
        s = pd.Series([1.0, 2.0, 3.0], name="test")
        result = FactorResult(name="test", values=s)
        frame = result.to_frame()
        assert list(frame.columns) == ["test"]
        assert len(frame) == 3

    def test_values_aligned(self, sample_df: pd.DataFrame) -> None:
        f = _DoubleClose()
        result = f.compute(sample_df)
        assert len(result.values) == len(sample_df)
        assert result.values.iloc[0] == pytest.approx(20.0)


class TestFactorABC:
    def test_cannot_instantiate(self) -> None:
        with pytest.raises(TypeError):
            Factor()  # type: ignore[abstract]

    def test_repr(self) -> None:
        f = _DoubleClose()
        assert "double_close" in repr(f)

    def test_compute_returns_factor_result(self, sample_df: pd.DataFrame) -> None:
        f = _DoubleClose()
        result = f.compute(sample_df)
        assert isinstance(result, FactorResult)
        assert result.name == "double_close"
