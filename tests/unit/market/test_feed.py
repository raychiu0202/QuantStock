"""T2.3.1: DataFeed + ParquetDataFeed 单元测试。"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from qs.commons.types import Symbol
from qs.market.feed import DataFeed, ParquetDataFeed
from qs.market.types import MarketData, Timeframe
from qs.storage.parquet_store import ParquetStore

_SHANGHAI = ZoneInfo("Asia/Shanghai")


def _make_kline_df(*, with_adjust: bool = True) -> pd.DataFrame:
    """构造 3 行 K 线 DataFrame。"""
    data: dict[str, object] = {
        "date": pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"]),
        "open": [10.0, 10.5, 10.2],
        "high": [10.5, 10.8, 10.6],
        "low": [9.8, 10.2, 10.0],
        "close": [10.2, 10.6, 10.4],
        "volume": [100000.0, 120000.0, 0.0],  # 第 3 行停牌
    }
    if with_adjust:
        # adjust_factor 逐行增大（含除权除息）
        data["adjust_factor"] = [1.0, 1.05, 1.10]
    return pd.DataFrame(data)


def _save_df(store: ParquetStore, df: pd.DataFrame, path: Path) -> None:
    store.save(df, path)


@pytest.fixture()
def store() -> ParquetStore:
    return ParquetStore()


class TestDataFeedABC:
    def test_cannot_instantiate(self) -> None:
        """TS-7: DataFeed 是 ABC，不可直接实例化。"""
        with pytest.raises(TypeError):
            DataFeed()  # type: ignore[abstract]


class TestParquetDataFeed:
    def test_iterates_market_data(self, store: ParquetStore, tmp_path: Path) -> None:
        """TS-1: 合法 Parquet → 正确迭代 MarketData 序列。"""
        df = _make_kline_df()
        path = tmp_path / "test.parquet"
        _save_df(store, df, path)

        feed = ParquetDataFeed(
            symbol=Symbol("510300"),
            timeframe=Timeframe.DAY,
            store=store,
            path=path,
        )
        bars = list(feed)
        # volume=0 的第 3 行被跳过
        assert len(bars) == 2
        assert all(isinstance(b, MarketData) for b in bars)
        assert bars[0].symbol == Symbol("510300")
        assert bars[0].timeframe == Timeframe.DAY

    def test_bars_sorted_by_date(self, store: ParquetStore, tmp_path: Path) -> None:
        """Bar 按日期升序排列。"""
        df = _make_kline_df()
        path = tmp_path / "test.parquet"
        _save_df(store, df, path)

        feed = ParquetDataFeed(
            symbol=Symbol("510300"),
            timeframe=Timeframe.DAY,
            store=store,
            path=path,
        )
        bars = list(feed)
        timestamps = [b.timestamp for b in bars]
        assert timestamps == sorted(timestamps)

    def test_forward_adjustment(self, store: ParquetStore, tmp_path: Path) -> None:
        """TS-2: 前复权计算正确。

        adjust_factor = [1.0, 1.05, 1.10]
        latest = 1.10

        row 0: raw_close=10.2, adj = 10.2 * 1.0 / 1.10 ≈ 9.273
        row 1: raw_close=10.6, adj = 10.6 * 1.05 / 1.10 ≈ 10.118
        """
        df = _make_kline_df(with_adjust=True)
        path = tmp_path / "test.parquet"
        _save_df(store, df, path)

        feed = ParquetDataFeed(
            symbol=Symbol("510300"),
            timeframe=Timeframe.DAY,
            store=store,
            path=path,
            apply_adjust=True,
        )
        bars = list(feed)
        assert len(bars) == 2  # 第 3 行停牌跳过

        # row 0: close = 10.2 * 1.0 / 1.10
        expected_close_0 = round(10.2 * 1.0 / 1.10, 4)
        assert abs(bars[0].close - expected_close_0) < 0.01

        # row 0: open = 10.0 * 1.0 / 1.10
        expected_open_0 = round(10.0 * 1.0 / 1.10, 4)
        assert abs(bars[0].open - expected_open_0) < 0.01

        # row 1: close = 10.6 * 1.05 / 1.10
        expected_close_1 = round(10.6 * 1.05 / 1.10, 4)
        assert abs(bars[1].close - expected_close_1) < 0.01

    def test_skip_suspended(self, store: ParquetStore, tmp_path: Path) -> None:
        """TS-3: 停牌 Bar（volume=0）被跳过。"""
        df = _make_kline_df()
        path = tmp_path / "test.parquet"
        _save_df(store, df, path)

        feed = ParquetDataFeed(
            symbol=Symbol("510300"),
            timeframe=Timeframe.DAY,
            store=store,
            path=path,
            skip_suspended=True,
        )
        bars = list(feed)
        assert len(bars) == 2
        # 所有 bar volume > 0
        assert all(b.volume > 0 for b in bars)

    def test_no_skip_when_disabled(self, store: ParquetStore, tmp_path: Path) -> None:
        """skip_suspended=False 时不过滤停牌。"""
        df = _make_kline_df()
        path = tmp_path / "test.parquet"
        _save_df(store, df, path)

        feed = ParquetDataFeed(
            symbol=Symbol("510300"),
            timeframe=Timeframe.DAY,
            store=store,
            path=path,
            skip_suspended=False,
        )
        bars = list(feed)
        assert len(bars) == 3

    def test_no_adjust(self, store: ParquetStore, tmp_path: Path) -> None:
        """TS-4: apply_adjust=False 返回原始价。"""
        df = _make_kline_df(with_adjust=True)
        path = tmp_path / "test.parquet"
        _save_df(store, df, path)

        feed = ParquetDataFeed(
            symbol=Symbol("510300"),
            timeframe=Timeframe.DAY,
            store=store,
            path=path,
            apply_adjust=False,
            skip_suspended=False,
        )
        bars = list(feed)
        assert bars[0].close == 10.2
        assert bars[0].open == 10.0

    def test_missing_adjust_factor_column(self, store: ParquetStore, tmp_path: Path) -> None:
        """TS-5: adjust_factor 列缺失时 factor=1.0（不复权）。"""
        df = _make_kline_df(with_adjust=False)
        path = tmp_path / "test.parquet"
        _save_df(store, df, path)

        feed = ParquetDataFeed(
            symbol=Symbol("510300"),
            timeframe=Timeframe.DAY,
            store=store,
            path=path,
            apply_adjust=True,
            skip_suspended=False,
        )
        bars = list(feed)
        # factor=1.0 时价格不变
        assert bars[0].close == 10.2
        assert bars[1].close == 10.6

    def test_empty_file(self, store: ParquetStore, tmp_path: Path) -> None:
        """TS-6: 空文件 → 迭代器无元素。"""
        df = pd.DataFrame(
            {
                "date": pd.Series(dtype="datetime64[ns]"),
                "open": pd.Series(dtype="float64"),
                "high": pd.Series(dtype="float64"),
                "low": pd.Series(dtype="float64"),
                "close": pd.Series(dtype="float64"),
                "volume": pd.Series(dtype="float64"),
            }
        )
        path = tmp_path / "empty.parquet"
        _save_df(store, df, path)

        feed = ParquetDataFeed(
            symbol=Symbol("510300"),
            timeframe=Timeframe.DAY,
            store=store,
            path=path,
        )
        bars = list(feed)
        assert len(bars) == 0

    def test_timestamp_is_shanghai_tz(self, store: ParquetStore, tmp_path: Path) -> None:
        """MarketData 的 timestamp 带 Asia/Shanghai 时区。"""
        df = _make_kline_df(with_adjust=False)
        path = tmp_path / "test.parquet"
        _save_df(store, df, path)

        feed = ParquetDataFeed(
            symbol=Symbol("510300"),
            timeframe=Timeframe.DAY,
            store=store,
            path=path,
            skip_suspended=False,
        )
        bars = list(feed)
        assert bars[0].timestamp.tzinfo is not None
        assert bars[0].timestamp == datetime(2024, 1, 2, tzinfo=_SHANGHAI)


class TestModuleDependencies:
    def test_no_forbidden_imports(self) -> None:
        """TS-8: 不依赖禁止的业务模块。"""
        mod = sys.modules.get("qs.market.feed")
        assert mod is not None
        source = Path(mod.__file__).read_text(encoding="utf-8")
        forbidden = (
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
