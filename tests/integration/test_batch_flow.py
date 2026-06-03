"""集成测试 — 批量回测完整流程。

用内存构造的 K 线数据跑通 3 只虚拟标的 → BatchRunner → 汇总 CSV。
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

from qs.commons.types import Symbol
from qs.execution.batch_runner import BatchRunner
from qs.market.types import MarketData, Timeframe
from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("000001")


def _bar(close: float, index: int, volume: float = 100000.0) -> MarketData:
    """构造测试 K 线。"""
    base = datetime(2024, 1, 2, tzinfo=_SHANGHAI)
    ts = base + timedelta(days=index)
    return MarketData(
        symbol=_SYMBOL,
        timestamp=ts,
        timeframe=Timeframe.DAY,
        open=close - 0.1,
        high=close + 0.3,
        low=close - 0.3,
        close=close,
        volume=volume,
    )


class _InMemoryFeed:
    def __init__(self, bars: list[MarketData]) -> None:
        self._bars = bars

    def __iter__(self):
        return iter(self._bars)


def _generate_trend_bars() -> list[MarketData]:
    """生成含趋势突破形态的 bar 序列。"""
    bars: list[MarketData] = []
    idx = 0
    for i in range(30):
        price = 10.0 + (i % 5) * 0.5
        bars.append(_bar(round(price, 2), idx, volume=50000.0))
        idx += 1
    for i in range(20):
        price = 12.0 + i * 0.5
        vol = 150000.0 if i < 5 else 80000.0
        bars.append(_bar(round(price, 2), idx, volume=vol))
        idx += 1
    for i in range(10):
        price = 22.0 + i * 0.3
        bars.append(_bar(round(price, 2), idx, volume=60000.0))
        idx += 1
    return bars


def test_batch_runner_with_in_memory_data(tmp_path: Path) -> None:
    """批量回测流程：mock 下载和 feed 创建，用内存数据验证。"""
    bars = _generate_trend_bars()
    feed = _InMemoryFeed(bars)

    strat = TrendBreakoutStrategy(
        breakout_period=5,
        stop_period=3,
        atr_period=3,
        volume_ma_period=5,
        volume_ratio_threshold=1.2,
        week_sma_short=2,
        week_sma_mid=3,
        week_sma_long=4,
    )

    # Mock ParquetDataFeed 返回内存数据
    # Mock BaoStockDataLoader 不需要下载
    # Mock data_path.exists() 返回 True
    fake_path = tmp_path / "fake.parquet"
    fake_path.touch()

    with (
        patch("qs.execution.batch_runner.BaoStockDataLoader"),
        patch("qs.execution.batch_runner.ParquetDataFeed", return_value=feed),
        patch("qs.execution.batch_runner.StoragePath") as mock_paths_cls,
    ):
        mock_paths = MagicMock()
        mock_paths_cls.return_value = mock_paths
        mock_paths.raw_parquet.return_value = fake_path

        runner = (
            BatchRunner("2024-01-01", "2024-06-30", strat)
            .symbols(["000001", "000002", "000003"])
            .cash(100000.0)
            .output_dir(tmp_path / "batch_report")
        )

        results = runner.run()

        # 3 只标的都有结果
        assert len(results) == 3
        # 结果按收益率降序排列
        for i in range(len(results) - 1):
            assert results[i].total_return >= results[i + 1].total_return

        # 汇总 CSV 生成
        csv_path = tmp_path / "batch_report" / "batch_summary.csv"
        assert csv_path.exists()

        # CSV 有正确的表头
        content = csv_path.read_text()
        assert "symbol" in content
        assert "total_return%" in content
