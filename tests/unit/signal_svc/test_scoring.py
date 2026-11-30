"""潜力分测试 — 边界与形态单调性。"""

from __future__ import annotations

import pandas as pd
import pytest

from qs.signal.scoring import potential_score
from qs.strategy.builtin.trend_follow import TrendAnalyzer

_ROWS = 140


def _frame(rising: bool) -> pd.DataFrame:
    closes: list[float] = []
    price = 10.0
    for _ in range(_ROWS):
        price *= 1.001 if rising else 0.999
        closes.append(price)
    volume = [1_000_000.0] * _ROWS
    return pd.DataFrame(
        {
            "date": pd.date_range("2023-01-02", periods=_ROWS, freq="B"),
            "open": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "close": closes,
            "volume": volume,
        }
    )


def _prepared(rising: bool) -> pd.DataFrame:
    return TrendAnalyzer().prepare(_frame(rising))


class TestPotentialScore:
    def test_rising_beats_falling(self) -> None:
        rising = _prepared(True)
        falling = _prepared(False)
        idx = len(rising) - 1
        assert potential_score(rising, idx, "bullish") > potential_score(falling, idx, "bearish")

    def test_regime_affects_score(self) -> None:
        df = _prepared(True)
        idx = len(df) - 1
        bullish = potential_score(df, idx, "bullish")
        bearish = potential_score(df, idx, "bearish")
        assert bullish > bearish

    @pytest.mark.parametrize("rising", [True, False])
    def test_score_in_bounds(self, rising: bool) -> None:
        df = _prepared(rising)
        score = potential_score(df, len(df) - 1, "ranging")
        assert 0.0 <= score <= 100.0

    def test_invalid_index_raises(self) -> None:
        df = _prepared(True)
        with pytest.raises(IndexError):
            potential_score(df, len(df), "bullish")
