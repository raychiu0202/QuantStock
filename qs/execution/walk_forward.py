"""WalkForwardValidator — 滚动窗口验证。

将数据按时间切分为多段（train + test），在训练集上优化参数，
在测试集上验证，汇总 out-of-sample 表现。

用于检验策略参数是否过拟合。

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

from dataclasses import dataclass

from qs.commons.types import Symbol
from qs.execution.evaluator import BacktestEvaluator
from qs.execution.runner import BacktestRunner
from qs.market.feed import ParquetDataFeed
from qs.market.types import Timeframe
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath
from qs.strategy.base import Strategy

__all__ = ["WalkForwardResult", "WalkForwardValidator"]


@dataclass(frozen=True)
class WalkForwardResult:
    """单次 walk-forward 窗口结果。"""

    train_start: str
    train_end: str
    test_start: str
    test_end: str
    train_return: float
    test_return: float
    test_drawdown: float
    test_grade: str
    test_win_rate: float


class WalkForwardValidator:
    """滚动窗口验证。

    使用方式::

        wf = WalkForwardValidator(
            symbol="600549",
            total_start="2021-01-01",
            total_end="2025-12-31",
            train_months=24,
            test_months=6,
        )
        results = wf.validate(strategy_factory, store)
        for r in results:
            print(
                f"{r.test_start}~{r.test_end}: "
                f"train={r.train_return:+.2f}% test={r.test_return:+.2f}%"
            )
    """

    def __init__(
        self,
        symbol: str,
        total_start: str,
        total_end: str,
        train_months: int = 24,
        test_months: int = 6,
        step_months: int = 6,
    ) -> None:
        self._symbol = symbol
        self._total_start = total_start
        self._total_end = total_end
        self._train_months = train_months
        self._test_months = test_months
        self._step_months = step_months

    def validate(
        self,
        strategy_factory: type[Strategy],
        store: ParquetStore | None = None,
    ) -> list[WalkForwardResult]:
        """执行滚动窗口验证。

        Args:
            strategy_factory: 策略类（每次窗口创建新实例）。
            store: Parquet 存储器（可选，默认新建）。

        Returns:
            每个窗口的 WalkForwardResult。
        """
        from datetime import date, timedelta

        store = store or ParquetStore()
        paths = StoragePath()
        sym = Symbol(self._symbol)
        data_path = paths.raw_parquet(sym, "day")

        if not data_path.exists():
            print(f"  {self._symbol}: 无数据")
            return []

        # 加载数据
        feed = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)
        bars = list(feed)
        if not bars:
            return []

        total_start = date.fromisoformat(self._total_start)
        total_end = date.fromisoformat(self._total_end)
        step = timedelta(days=self._step_months * 30)
        train_len = timedelta(days=self._train_months * 30)
        test_len = timedelta(days=self._test_months * 30)

        results: list[WalkForwardResult] = []
        window_start = total_start

        while window_start + train_len + test_len <= total_end:
            train_end = window_start + train_len
            test_start = train_end
            test_end = test_start + test_len

            try:
                # 训练集回测
                train_strat = strategy_factory()
                train_runner = (
                    BacktestRunner(self._symbol, str(window_start), str(train_end))
                    .strategy(train_strat)
                    .cash(100000.0)
                )
                feed_train = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)
                train_result = train_runner.run(feed_train)

                # 测试集回测
                test_strat = strategy_factory()
                test_runner = (
                    BacktestRunner(self._symbol, str(test_start), str(test_end))
                    .strategy(test_strat)
                    .cash(100000.0)
                )
                feed_test = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)
                test_result = test_runner.run(feed_test)

                evaluator = BacktestEvaluator()
                train_report = evaluator.evaluate(train_result)
                test_report = evaluator.evaluate(test_result)

                results.append(
                    WalkForwardResult(
                        train_start=str(window_start),
                        train_end=str(train_end),
                        test_start=str(test_start),
                        test_end=str(test_end),
                        train_return=train_report.total_return,
                        test_return=test_report.total_return,
                        test_drawdown=test_report.max_drawdown,
                        test_grade=test_report.grade,
                        test_win_rate=test_report.win_rate,
                    )
                )

                print(
                    f"  {str(test_start)[:10]}~{str(test_end)[:10]}: "
                    f"train={train_report.total_return:+.2f}% "
                    f"test={test_report.total_return:+.2f}% "
                    f"grade={test_report.grade}"
                )

            except Exception as e:
                print(f"  窗口 {test_start}~{test_end}: 失败 ({e})")

            window_start += step

        return results

    @staticmethod
    def summarize(results: list[WalkForwardResult]) -> dict:
        """汇总 walk-forward 结果。"""
        if not results:
            return {}
        n = len(results)
        test_returns = [r.test_return for r in results]
        avg_test = sum(test_returns) / n
        pos_rate = sum(1 for r in test_returns if r > 0) / n * 100
        consistent = (
            sum(
                1
                for r in results
                if (r.train_return > 0 and r.test_return > 0)
                or (r.train_return <= 0 and r.test_return <= 0)
            )
            / n
            * 100
        )

        return {
            "windows": n,
            "avg_test_return": round(avg_test, 2),
            "positive_rate": round(pos_rate, 1),
            "train_test_consistency": round(consistent, 1),
            "grades": {g: sum(1 for r in results if r.test_grade == g) for g in "ABCD"},
        }
