"""ParamScanner — 参数网格搜索。

在多只标的上测试不同参数组合，找到最优参数。

使用方式::

    scanner = ParamScanner(["600549", "002558"], "2024-01-01", "2025-12-31")
    results = scanner.param_grid(
        breakout_period=[10, 15, 20, 25],
        volume_ratio_threshold=[1.0, 1.2, 1.5, 2.0],
        stop_period=[5, 8, 10, 15],
    ).run()

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass

from qs.execution.batch_runner import BatchResult, _extract_metrics
from qs.execution.runner import BacktestRunner
from qs.market.feed import ParquetDataFeed
from qs.market.types import Timeframe
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath
from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

__all__ = ["ParamCombo", "ParamScanner"]


@dataclass(frozen=True)
class ParamCombo:
    """一组参数在所有标的上的汇总表现。"""

    params: dict[str, int | float]
    avg_return: float
    avg_drawdown: float
    avg_win_rate: float
    hit_rate: float
    total_trades: int


class ParamScanner:
    """参数网格搜索。

    对 TrendBreakoutStrategy 的关键参数做组合搜索，
    在每只标的上跑回测，汇总找最优参数组合。
    """

    def __init__(self, symbols: list[str], start: str, end: str) -> None:
        self._symbols = symbols
        self._start = start
        self._end = end
        self._grid: dict[str, list[int | float]] = {}
        self._cash: float = 100000.0

    def param_grid(self, **kwargs: list[int | float]) -> ParamScanner:
        """设置参数搜索网格。"""
        self._grid = kwargs
        return self

    def cash(self, amount: float) -> ParamScanner:
        self._cash = amount
        return self

    def run(self) -> list[ParamCombo]:
        """执行参数扫描，返回结果列表（按 avg_return 降序）。"""
        if not self._grid:
            raise ValueError("必须通过 param_grid() 设置参数范围")

        # 生成所有参数组合
        keys = list(self._grid.keys())
        values = list(self._grid.values())
        combos = [dict(zip(keys, combo, strict=True)) for combo in itertools.product(*values)]

        # 预加载数据路径
        paths = StoragePath()
        store = ParquetStore()

        results: list[ParamCombo] = []
        total_combos = len(combos)

        for ci, params in enumerate(combos):
            combo_results: list[BatchResult] = []

            for symbol in self._symbols:
                from qs.commons.types import Symbol

                sym = Symbol(symbol)
                data_path = paths.raw_parquet(sym, "day")

                if not data_path.exists():
                    continue

                try:
                    feed = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)
                    bars = list(feed)
                    if not bars:
                        continue

                    feed = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)

                    # 用当前参数组合创建策略
                    strat = TrendBreakoutStrategy(**params)  # type: ignore[arg-type]
                    runner = (
                        BacktestRunner(symbol, self._start, self._end)
                        .strategy(strat)
                        .cash(self._cash)
                    )
                    result = runner.run(feed)
                    combo_results.append(_extract_metrics(result))
                except Exception:
                    continue

            if combo_results:
                avg_ret = sum(r.total_return for r in combo_results) / len(combo_results)
                avg_dd = sum(r.max_drawdown for r in combo_results) / len(combo_results)
                avg_wr = sum(r.win_rate for r in combo_results) / len(combo_results)
                hit = sum(1 for r in combo_results if r.total_return > 0) / len(combo_results) * 100
                total_trades = sum(r.num_trades for r in combo_results)

                results.append(
                    ParamCombo(
                        params=params,
                        avg_return=round(avg_ret, 2),
                        avg_drawdown=round(avg_dd, 2),
                        avg_win_rate=round(avg_wr, 2),
                        hit_rate=round(hit, 1),
                        total_trades=total_trades,
                    )
                )

            if (ci + 1) % 16 == 0:
                print(f"  扫描进度: {ci + 1}/{total_combos}")

        results.sort(key=lambda r: r.avg_return, reverse=True)
        return results
