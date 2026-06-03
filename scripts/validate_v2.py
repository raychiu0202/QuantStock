"""快速验证新版 CombinedStrategy。"""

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


def stats(results):
    n = len(results)
    return {
        "avg_ret": sum(r.total_return for r in results) / n,
        "avg_dd": sum(r.max_drawdown for r in results) / n,
        "hit": sum(1 for r in results if r.total_return > 0) / n * 100,
        "A": sum(1 for r in results if r.grade == "A"),
        "wr": sum(r.win_rate for r in results) / n,
    }


def main():
    start, end = "2023-01-01", "2025-12-31"
    paths = StoragePath()
    symbols = sorted(
        p.name.split("_")[0]
        for p in paths.raw_dir.glob("*_day.parquet")
        if not p.name.startswith("510")
    )
    print(f"=== 三策略对比：{len(symbols)} 只 ===\n")

    results = {"combined": [], "tb": [], "br": []}
    strategies = {
        "combined": CombinedStrategy(),
        "tb": TrendBreakoutStrategy(breakout_period=15, volume_ratio_threshold=1.5, stop_period=10),
        "br": BollingerRevertStrategy(),
    }

    for name, strat in strategies.items():
        print(f">>> {name}")
        for i, sym in enumerate(symbols):
            r = run_single(sym, strat, start, end)
            if r:
                results[name].append(r)
            if (i + 1) % 10 == 0:
                print(f"  进度: {i + 1}/{len(symbols)}")
        print(f"  完成: {len(results[name])} 只\n")

    cs = stats(results["combined"])
    ts = stats(results["tb"])
    bs = stats(results["br"])

    print(f"{'=' * 70}")
    print(f"{'指标':<10} {'Combined':>14} {'TrendBreak':>14} {'Bollinger':>14}")
    print("-" * 70)
    for label, key in [("平均收益", "avg_ret"), ("平均回撤", "avg_dd"), ("平均胜率", "wr")]:
        c_v, t_v, b_v = cs[key], ts[key], bs[key]
        print(f"{label:<10} {c_v:>+13.2f}% {t_v:>+13.2f}% {b_v:>+13.2f}%")
    print(f"{'盈利占比':<10} {cs['hit']:>13.1f}% {ts['hit']:>13.1f}% {bs['hit']:>13.1f}%")
    print(f"{'盈利占比':<10} {cs['hit']:>13.1f}% {ts['hit']:>13.1f}% {bs['hit']:>13.1f}%")
    print(f"{'A级标的':<10} {cs['A']:>13} {ts['A']:>13} {bs['A']:>13}")
    print(f"{'=' * 70}")

    # Combined top 5
    print("\n--- Combined Top 5 ---")
    for r in sorted(results["combined"], key=lambda x: x.total_return, reverse=True)[:5]:
        print(
            f"  {r.symbol:<8} {r.grade:>2} "
            f"收益={r.total_return:>+7.2f}% 回撤={r.max_drawdown:>6.2f}%"
        )

    # 互补分析
    c_map = {r.symbol: r for r in results["combined"]}
    b_map = {r.symbol: r for r in results["br"]}
    common = set(c_map) & set(b_map)
    c_better = sum(1 for s in common if c_map[s].total_return > b_map[s].total_return)
    print(f"\nCombined 优于 BollingerRevert: {c_better}/{len(common)} 只")


if __name__ == "__main__":
    main()
