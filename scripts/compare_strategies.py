"""对比 TrendBreakout vs BollingerRevert 策略。"""

from __future__ import annotations

import sys
from pathlib import Path

# 确保 qs 包可导入
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qs.commons.types import Symbol
from qs.execution.batch_runner import BatchResult, _extract_metrics
from qs.execution.runner import BacktestRunner
from qs.market.feed import ParquetDataFeed
from qs.market.types import Timeframe
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath
from qs.strategy.base import Strategy
from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy
from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy


def run_single(symbol: str, strategy: Strategy, start: str, end: str) -> BatchResult | None:
    """对单只标的跑回测。"""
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
        print(f"  {symbol}: 失败 ({e})")
        return None


def main() -> None:
    start = "2023-01-01"
    end = "2025-12-31"

    paths = StoragePath()
    symbols = sorted(p.name.split("_")[0] for p in paths.raw_dir.glob("*_day.parquet"))

    print(f"=== 对比回测：{len(symbols)} 只标的，{start} ~ {end} ===\n")

    # 过滤掉指数 ETF（510xxx）
    stock_symbols = [s for s in symbols if not s.startswith("510")]
    print(f"实际股票数：{len(stock_symbols)}\n")

    # Strategy 1: TrendBreakout（最优参数）
    print(">>> TrendBreakout 策略（breakout=15, vol_ratio=1.5, stop=10, trailing=5%）")
    tb_results: list[BatchResult] = []
    tb_strategy = TrendBreakoutStrategy(
        breakout_period=15, volume_ratio_threshold=1.5, stop_period=10
    )
    for i, sym in enumerate(stock_symbols):
        r = run_single(sym, tb_strategy, start, end)
        if r:
            tb_results.append(r)
            if (i + 1) % 10 == 0:
                print(f"  进度: {i + 1}/{len(stock_symbols)}")
    print(f"  完成: {len(tb_results)} 只有效\n")

    # Strategy 2: BollingerRevert
    print(">>> BollingerRevert 策略（默认参数）")
    br_results: list[BatchResult] = []
    br_strategy = BollingerRevertStrategy()
    for i, sym in enumerate(stock_symbols):
        r = run_single(sym, br_strategy, start, end)
        if r:
            br_results.append(r)
            if (i + 1) % 10 == 0:
                print(f"  进度: {i + 1}/{len(stock_symbols)}")
    print(f"  完成: {len(br_results)} 只有效\n")

    # 汇总对比
    def stats(results: list[BatchResult]) -> dict:
        if not results:
            return {}
        n = len(results)
        avg_ret = sum(r.total_return for r in results) / n
        avg_dd = sum(r.max_drawdown for r in results) / n
        avg_wr = sum(r.win_rate for r in results) / n
        hit = sum(1 for r in results if r.total_return > 0) / n * 100
        a_count = sum(1 for r in results if r.grade == "A")
        b_count = sum(1 for r in results if r.grade == "B")
        return {
            "avg_return": avg_ret,
            "avg_drawdown": avg_dd,
            "avg_winrate": avg_wr,
            "hit_rate": hit,
            "A": a_count,
            "B": b_count,
            "total": n,
        }

    tb_s = stats(tb_results)
    br_s = stats(br_results)

    print("=" * 65)
    print(f"{'指标':<12} {'TrendBreakout':>15} {'BollingerRevert':>15}")
    print("-" * 65)
    tb_r = tb_s.get("avg_return", 0)
    br_r = br_s.get("avg_return", 0)
    print(f"{'平均收益率':<12} {tb_r:>+14.2f}% {br_r:>+14.2f}%")
    tb_d = tb_s.get("avg_drawdown", 0)
    br_d = br_s.get("avg_drawdown", 0)
    print(f"{'平均回撤':<12} {tb_d:>14.2f}% {br_d:>14.2f}%")
    tb_w = tb_s.get("avg_winrate", 0)
    br_w = br_s.get("avg_winrate", 0)
    print(f"{'平均胜率':<12} {tb_w:>14.2f}% {br_w:>14.2f}%")
    print(f"{'盈利占比':<12} {tb_s.get('hit_rate', 0):>14.1f}% {br_s.get('hit_rate', 0):>14.1f}%")
    print(f"{'A级标的':<12} {tb_s.get('A', 0):>14} {br_s.get('A', 0):>14}")
    print(f"{'B级标的':<12} {tb_s.get('B', 0):>14} {br_s.get('B', 0):>14}")
    print(f"{'有效标的':<12} {tb_s.get('total', 0):>14} {br_s.get('total', 0):>14}")
    print("=" * 65)

    # 找出两种策略都盈利但表现不同的标的
    tb_map = {r.symbol: r for r in tb_results}
    br_map = {r.symbol: r for r in br_results}
    common = set(tb_map) & set(br_map)

    print("\n--- 互补性分析 ---")
    tb_only_win = [s for s in common if tb_map[s].total_return > 0 and br_map[s].total_return <= 0]
    br_only_win = [s for s in common if br_map[s].total_return > 0 and tb_map[s].total_return <= 0]
    both_win = [s for s in common if tb_map[s].total_return > 0 and br_map[s].total_return > 0]

    print(f"TrendBreakout 独赢: {len(tb_only_win)} 只 → {tb_only_win[:5]}")
    print(f"BollingerRevert 独赢: {len(br_only_win)} 只 → {br_only_win[:5]}")
    print(f"两者都赢: {len(both_win)} 只 → {both_win[:5]}")

    # Top 5 for each
    print("\n--- TrendBreakout Top 5 ---")
    for r in sorted(tb_results, key=lambda x: x.total_return, reverse=True)[:5]:
        line = (
            f"  {r.symbol:<8} {r.grade:>2} "
            f"收益={r.total_return:>+7.2f}% "
            f"回撤={r.max_drawdown:>6.2f}%"
        )
        print(line)

    print("\n--- BollingerRevert Top 5 ---")
    for r in sorted(br_results, key=lambda x: x.total_return, reverse=True)[:5]:
        line = (
            f"  {r.symbol:<8} {r.grade:>2} "
            f"收益={r.total_return:>+7.2f}% "
            f"回撤={r.max_drawdown:>6.2f}%"
        )
        print(line)


if __name__ == "__main__":
    main()
