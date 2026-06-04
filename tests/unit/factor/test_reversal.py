"""反转因子测试。"""

from __future__ import annotations

import pandas as pd
import pytest

from qs.factor.builtin.reversal import ReversalFactor


@pytest.fixture()
def simple_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"],
            "open": [10, 12, 11, 10],
            "high": [10.5, 12.5, 11.5, 10.5],
            "low": [9.5, 11.5, 10.5, 9.5],
            "close": [10, 12, 11, 10],
            "volume": [100000, 110000, 90000, 80000],
        }
    )


class TestReversalFactor:
    def test_name(self) -> None:
        f = ReversalFactor(period=5)
        assert f.name == "reversal_5d"

    def test_invalid_period(self) -> None:
        with pytest.raises(ValueError):
            ReversalFactor(period=0)

    def test_negative_of_return(self, simple_df: pd.DataFrame) -> None:
        f = ReversalFactor(period=1)
        result = f.compute(simple_df)
        # reversal = -pct_change(1)
        # close: 10, 12, 11, 10
        # pct_change(1): NaN, 0.2, -1/12, -1/11
        # reversal: NaN, -0.2, 1/12, 1/11
        assert result.values.isna().iloc[0]
        assert result.values.iloc[1] == pytest.approx(-0.2)
        assert result.values.iloc[2] == pytest.approx(1 / 12)
