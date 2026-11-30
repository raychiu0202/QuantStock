"""TrendAnalyzer 单元测试。"""

from __future__ import annotations

import pandas as pd

from qs.strategy.builtin.trend_follow import (
    ACTION_ADD,
    ACTION_ENTRY,
    ACTION_EXIT,
    ACTION_HOLD,
    ACTION_NONE,
    ACTION_REDUCE,
    TrendAnalyzer,
    TrendConfig,
    TrendPosition,
)


def _raw_frame(rows: int = 160) -> pd.DataFrame:
    """构造一段稳定上涨的日线数据。"""
    closes = [10.0 + i * 0.05 for i in range(rows)]
    return pd.DataFrame(
        {
            "date": pd.date_range("2022-01-03", periods=rows, freq="B"),
            "open": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "close": closes,
            "volume": [1_000_000.0] * rows,
        }
    )


def _prepared_row(**overrides: float | str) -> pd.DataFrame:
    """构造一行已准备好的指标数据，方便单条规则测试。"""
    values: dict[str, list[float | str]] = {
        "date": ["2024-01-02"],
        "open": [10.0],
        "high": [10.2],
        "low": [9.8],
        "close": [10.0],
        "volume": [1_000_000.0],
        "ma_fast": [9.5],
        "ma_slow": [9.0],
        "ma_slow_slope": [0.1],
        "high_breakout": [9.9],
        "atr": [0.3],
        "volume_ratio": [1.0],
        "ret20": [0.05],
        "weekly_ma": [8.8],
    }
    for key, value in overrides.items():
        values[key] = [value]
    return pd.DataFrame(values)


def _position(**overrides: float | int | bool | str) -> TrendPosition:
    """构造一个持仓状态。"""
    values: dict[str, float | int | bool | str] = {
        "entry_price": 10.0,
        "entry_date": "2024-01-02",
        "quantity": 1000,
        "initial_quantity": 1000,
        "initial_stop_distance": 1.0,
        "stop_price": 9.0,
        "avg_cost": 10.0,
        "highest_high": 10.5,
    }
    values.update(overrides)
    return TrendPosition(**values)  # type: ignore[arg-type]


class TestPrepare:
    def test_adds_indicator_columns(self) -> None:
        analyzer = TrendAnalyzer()
        out = analyzer.prepare(_raw_frame())
        for col in (
            "ma_fast",
            "ma_slow",
            "ma_slow_slope",
            "high_breakout",
            "atr",
            "volume_ratio",
            "ret20",
            "weekly_ma",
        ):
            assert col in out.columns
        assert not pd.isna(out["ma_slow"].iloc[-1])
        assert not pd.isna(out["weekly_ma"].iloc[-1])


class TestEntry:
    def test_breakout_with_volume_enters(self) -> None:
        analyzer = TrendAnalyzer()
        df = analyzer.prepare(_raw_frame())
        df.loc[df.index[-1], "close"] = float(df["high"].iloc[-21:-1].max()) * 1.02
        df.loc[df.index[-1], "high"] = float(df["close"].iloc[-1]) * 1.005
        df.loc[df.index[-1], "volume"] = 3_000_000.0
        df = analyzer.prepare(df)

        decision = analyzer.evaluate(df, len(df) - 1, None, "bullish")

        assert decision.action == ACTION_ENTRY
        assert decision.stop_price < float(df["close"].iloc[-1])
        assert decision.stop_distance > 0

    def test_bearish_regime_blocks_entry(self) -> None:
        analyzer = TrendAnalyzer()
        df = analyzer.prepare(_raw_frame())
        df.loc[df.index[-1], "close"] = float(df["close"].iloc[-1]) * 1.03
        df.loc[df.index[-1], "volume"] = 3_000_000.0
        df = analyzer.prepare(df)

        decision = analyzer.evaluate(df, len(df) - 1, None, "bearish")

        assert decision.action == ACTION_NONE

    def test_low_volume_blocks_entry(self) -> None:
        analyzer = TrendAnalyzer()
        df = _prepared_row(close=10.1, high_breakout=9.9, volume_ratio=1.1)
        decision = analyzer.evaluate(df, 0, None, "bullish")
        assert decision.action == ACTION_NONE


class TestHolding:
    def test_stop_loss_exits(self) -> None:
        analyzer = TrendAnalyzer()
        df = _prepared_row(close=8.8, ma_fast=9.0, ma_slow=8.0)
        pos = _position(stop_price=9.0)

        decision = analyzer.evaluate(df, 0, pos, "ranging")

        assert decision.action == ACTION_EXIT
        assert "止损" in decision.reason

    def test_below_ma_slow_exits(self) -> None:
        analyzer = TrendAnalyzer()
        df = _prepared_row(close=8.5, ma_fast=9.0, ma_slow=9.2)
        pos = _position(stop_price=7.5)

        decision = analyzer.evaluate(df, 0, pos, "ranging")

        assert decision.action == ACTION_EXIT
        assert "MA60" in decision.reason

    def test_two_days_below_ma20_reduces(self) -> None:
        analyzer = TrendAnalyzer()
        pos = _position(stop_price=8.0)
        df = _prepared_row(close=9.0, ma_fast=9.5, ma_slow=8.0)

        first = analyzer.evaluate(df, 0, pos, "ranging")
        second = analyzer.evaluate(df, 0, pos, "ranging")

        assert first.action == ACTION_HOLD
        assert second.action == ACTION_REDUCE

    def test_add_after_one_r_breakout(self) -> None:
        analyzer = TrendAnalyzer()
        pos = _position(stop_price=10.0, highest_high=10.8)
        df = _prepared_row(
            close=11.2,
            high_breakout=11.0,
            volume_ratio=1.6,
            ma_fast=10.5,
            ma_slow=9.5,
        )

        decision = analyzer.evaluate(df, 0, pos, "bullish")

        assert decision.action == ACTION_ADD
        assert pos.added is True
        assert pos.stop_price >= pos.entry_price


class TestSizing:
    def test_entry_risk_and_cap(self) -> None:
        analyzer = TrendAnalyzer(TrendConfig(risk_per_trade=0.005, initial_position_cap=0.15))
        # R=500，止损距离 0.6 → 833 股，向下取整 800
        assert analyzer.size_entry(100_000.0, 10.0, 0.6) == 800
        # 止损距离 1.0 → 500 股
        assert analyzer.size_entry(100_000.0, 10.0, 1.0) == 500

    def test_entry_cap_by_position_limit(self) -> None:
        analyzer = TrendAnalyzer(TrendConfig(initial_position_cap=0.15))
        # 价格 100，15% 上限 = 150 股 → 100 股
        assert analyzer.size_entry(100_000.0, 100.0, 0.5) == 100

    def test_add_size(self) -> None:
        analyzer = TrendAnalyzer(TrendConfig(add_fraction=0.5, max_position_pct=0.25))
        pos = _position(quantity=1000, initial_quantity=1000)
        # 首仓 50% = 500 股；10 元时总市值 1.5 万 < 2.5 万上限
        assert analyzer.size_add(100_000.0, 10.0, pos) == 500
