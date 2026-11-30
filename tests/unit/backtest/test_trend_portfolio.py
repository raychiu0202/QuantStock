"""TrendPortfolioBacktester 单元测试。"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import pandas as pd
import pytest

from qs.backtest.trend_portfolio import (
    TrendBacktestConfig,
    TrendPortfolioBacktester,
)
from qs.strategy.builtin.trend_follow import TrendConfig

_BREAKOUT_IDX = 130
_ROWS = 220


def _tradable_frame(date_offset: int = 0) -> pd.DataFrame:
    """构造一段先缓涨、再放量突破、最后下跌的日线数据。"""
    dates = pd.date_range("2024-01-01", periods=_ROWS, freq="B")
    closes: list[float] = []
    price = 10.0
    for i in range(_ROWS):
        if i == _BREAKOUT_IDX:
            price *= 1.06
        elif i < _BREAKOUT_IDX:
            price *= 1.003
        elif i < 170:
            price *= 1.005
        else:
            price *= 0.988
        closes.append(price)
    volume = [1_000_000.0] * _ROWS
    volume[_BREAKOUT_IDX] = 3_000_000.0
    return pd.DataFrame(
        {
            "date": dates,
            "open": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "close": closes,
            "volume": volume,
            "adjust_factor": [1.0] * _ROWS,
        }
    )


def _index_frame() -> pd.DataFrame:
    """构造持续上涨的大盘指数，保持 bullish。"""
    dates = pd.date_range("2024-01-01", periods=_ROWS, freq="B")
    closes = [3000.0 * (1.002**i) for i in range(_ROWS)]
    return pd.DataFrame(
        {
            "date": dates,
            "open": closes,
            "high": [c * 1.005 for c in closes],
            "low": [c * 0.995 for c in closes],
            "close": closes,
            "volume": [1e8] * _ROWS,
            "adjust_factor": [1.0] * _ROWS,
        }
    )


@pytest.fixture()
def data_dir(tmp_path: Path) -> Path:
    frame = _tradable_frame()
    for sym in ("TRD001", "TRD002"):
        frame.to_parquet(tmp_path / f"{sym}_day.parquet")
    _index_frame().to_parquet(tmp_path / "510300_day.parquet")
    return tmp_path


def _run(data_dir: Path, **overrides: object) -> object:
    trend = TrendConfig(**overrides.get("trend", {}))  # type: ignore[arg-type]
    cfg = TrendBacktestConfig(
        symbols=tuple(overrides.get("symbols", ("TRD001",))),  # type: ignore[arg-type]
        start="2024-06-03",
        end="2025-01-31",
        initial_cash=100_000.0,
        trend=trend,
    )
    return TrendPortfolioBacktester(cfg, data_dir=data_dir).run()


def _max_concurrent(trades: list) -> int:
    """按日收盘后统计最大并发持仓数。"""
    holdings: dict[str, int] = defaultdict(int)
    by_date: dict[str, list] = defaultdict(list)
    for t in trades:
        by_date[t.date].append(t)
    peak = 0
    for date in sorted(by_date):
        for t in by_date[date]:
            if t.side == "buy":
                holdings[t.symbol] += t.quantity
            else:
                holdings[t.symbol] -= t.quantity
        peak = max(peak, sum(1 for q in holdings.values() if q > 0))
    return peak


class TestExecution:
    def test_enters_at_next_open(self, data_dir: Path) -> None:
        """买入在信号次日开盘成交（含滑点）。"""
        result = _run(data_dir)
        buys = [t for t in result.trades if t.side == "buy"]
        assert buys, "应至少有一次突破建仓"

        frame = _tradable_frame()
        open_by_date = {
            d.strftime("%Y-%m-%d"): o for d, o in zip(frame["date"], frame["open"], strict=False)
        }
        first = buys[0]
        expected = open_by_date[first.date] * 1.001
        assert first.price == pytest.approx(expected, rel=1e-9)

    def test_never_trades_index_symbol(self, data_dir: Path) -> None:
        """510300 只作大盘择时与基准，不参与交易。"""
        result = _run(data_dir)
        assert all(t.symbol == "TRD001" for t in result.trades)

    def test_round_trip_produces_sell(self, data_dir: Path) -> None:
        """上涨后转为下跌应触发清仓，形成完整买卖。"""
        result = _run(data_dir)
        assert any(t.side == "buy" for t in result.trades)
        assert any(t.side == "sell" for t in result.trades)

    def test_max_positions_respected(self, data_dir: Path) -> None:
        """同日多只突破时，最大持仓数约束生效。"""
        result = _run(
            data_dir,
            symbols=("TRD001", "TRD002"),
            trend={"max_positions": 1},
        )
        assert _max_concurrent(result.trades) <= 1

    def test_exposure_within_cap(self, data_dir: Path) -> None:
        """总仓位不超过大盘状态对应的上限（bullish 80%）。"""
        result = _run(data_dir)
        assert result.equity_curve["exposure"].max() <= 0.80 + 1e-9


class TestMetrics:
    def test_metrics_and_benchmarks_present(self, data_dir: Path) -> None:
        result = _run(data_dir)
        for key in ("final_equity", "total_return", "max_drawdown", "sharpe", "n_sells"):
            assert key in result.metrics
        assert set(result.benchmark_metrics) >= {"equal_weight", "index"}
        assert not result.benchmark_curve.empty

    def test_empty_range_raises(self, data_dir: Path) -> None:
        cfg = TrendBacktestConfig(
            symbols=("TRD001",),
            start="2030-01-01",
            end="2030-02-01",
        )
        with pytest.raises(ValueError, match="没有数据"):
            TrendPortfolioBacktester(cfg, data_dir=data_dir).run()
