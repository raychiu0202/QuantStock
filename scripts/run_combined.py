"""快速验证 CombinedStrategy vs 单策略。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qs.commons.types import Symbol
from qs.execution.batch_runner import _extract_metrics
from qs.execution.runner import BacktestRunner
from qs.market.feed import ParquetDataFeed
from qs.market.types import Timeframe
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath
from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy
from qs.strategy.builtin.combined import CombinedStrategy
from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy


def run_single(symbol: str, strategy, start: str, end: str):
    paths = StoragePath()
    store = ParquetStore()
    sym = Symbol(symbol)
    data_path = paths.raw_parquet(sym, "day")
    if not data_path.exists():
        return None
    try:
        feed = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)
        bars = list(feed)
        if not bars:
            return None
        feed = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)
        runner = BacktestRunner(symbol, start, end).strategy(strategy).cash(100000.0)
        result = runner.run(feed)
        return _extract_metrics(result)
    except Exception as e:
        print(f"  {symbol}: {e}")
        return None


def main():
    start, end = "2023-01-01", "2025-12-31"
    paths = StoragePath()
    symbols = sorted(
        p.name.split("_")[0]
        for p in paths.raw_dir.glob("*_day.parquet")
        if not p.name.startswith("510")
    )
    print(f"=== CombinedStrategy 验证：{len(symbols)} 只 ===\n")

    # Combined
    print(">>> Combined 策略")
    c_results = []
    for i, sym in enumerate(symbols):
        r = run_single(sym, CombinedStrategy(), start, end)
        if r:
            c_results.append(r)
        if (i + 1) % 10 == 0:
            print(f"  进度: {i + 1}/{len(symbols)}")
    print(f"  完成: {len(c_results)} 只\n")

    # 对比 TB / BR
    tb_results = []
    br_results = []
    print(">>> 单策略对比")
    for i, sym in enumerate(symbols):
        r = run_single(
            sym,
            TrendBreakoutStrategy(breakout_period=15, volume_ratio_threshold=1.5, stop_period=10),
            start,
            end,
        )
        if r:
            tb_results.append(r)
        r = run_single(sym, BollingerRevertStrategy(), start, end)
        if r:
            br_results.append(r)
        if (i + 1) % 10 == 0:
            print(f"  进度: {i + 1}/{len(symbols)}")

    def stats(results):
        n = len(results)
        return {
            "avg_ret": sum(r.total_return for r in results) / n,
            "avg_dd": sum(r.max_drawdown for r in results) / n,
            "hit": sum(1 for r in results if r.total_return > 0) / n * 100,
            "A": sum(1 for r in results if r.grade == "A"),
        }

    print(f"\n{'=' * 60}")
    print(f"{'指标':<12} {'Combined':>12} {'TrendBreak':>12} {'Bollinger':>12}")
    print("-" * 60)
    cs, ts, bs = stats(c_results), stats(tb_results), stats(br_results)
    for label, key in [("平均收益", "avg_ret"), ("平均回撤", "avg_dd"), ("盈利占比", "hit")]:
        print(f"{label:<12} {cs[key]:>+11.2f}% {ts[key]:>+11.2f}% {bs[key]:>+11.2f}%")
    print(f"{'A级标的':<12} {cs['A']:>11} {ts['A']:>11} {bs['A']:>11}")
    print(f"{'=' * 60}")

    # Top 5
    print("\n--- Combined Top 5 ---")
    for r in sorted(c_results, key=lambda x: x.total_return, reverse=True)[:5]:
        print(
            f"  {r.symbol:<8} {r.grade:>2} "
            f"收益={r.total_return:>+7.2f}% 回撤={r.max_drawdown:>6.2f}%"
        )


if __name__ == "__main__":
    main()
