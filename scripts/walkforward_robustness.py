"""Walk-forward 验证 + 参数稳健性检验。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qs.commons.types import Symbol
from qs.execution.evaluator import BacktestEvaluator
from qs.execution.runner import BacktestRunner
from qs.execution.walk_forward import WalkForwardValidator
from qs.market.feed import ParquetDataFeed
from qs.market.types import Timeframe
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath
from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy


def walk_forward_test():
    """Walk-forward 验证：用几只代表性标的测试。"""
    test_symbols = ["600549", "002558", "000858", "603986"]
    print("=" * 65)
    print("WALK-FORWARD 验证（24月训练 + 6月测试，步进6月）")
    print("=" * 65)

    store = ParquetStore()
    for sym in test_symbols:
        paths = StoragePath()
        data_path = paths.raw_parquet(Symbol(sym), "day")
        if not data_path.exists():
            print(f"\n  {sym}: 无数据，跳过")
            continue

        print(f"\n--- {sym}: BollingerRevert ---")
        wf = WalkForwardValidator(
            symbol=sym,
            total_start="2021-01-01",
            total_end="2025-12-31",
            train_months=24,
            test_months=6,
            step_months=6,
        )
        results = wf.validate(BollingerRevertStrategy, store)
        if results:
            summary = WalkForwardValidator.summarize(results)
            print(
                f"  汇总: 窗口={summary['windows']}, "
                f"平均测试收益={summary['avg_test_return']:+.2f}%, "
                f"正收益占比={summary['positive_rate']:.1f}%, "
                f"一致性={summary['train_test_consistency']:.1f}%"
            )


def param_robustness_test():
    """参数稳健性：不同时间段的参数效果。"""
    print("\n" + "=" * 65)
    print("参数稳健性检验（不同时间段）")
    print("=" * 65)

    periods = [
        ("2021-01-01", "2022-12-31", "2021-2022"),
        ("2023-01-01", "2024-12-31", "2023-2024"),
        ("2024-01-01", "2025-12-31", "2024-2025"),
    ]

    # 选几个有数据的标的
    test_symbols = ["600549", "002558", "000858"]
    store = ParquetStore()

    for period_start, period_end, label in periods:
        print(f"\n--- {label} ---")
        for sym in test_symbols:
            paths = StoragePath()
            data_path = paths.raw_parquet(Symbol(sym), "day")
            if not data_path.exists():
                continue

            try:
                # BR 默认参数
                feed = ParquetDataFeed(Symbol(sym), Timeframe.DAY, store, data_path)
                bars = list(feed)
                if not bars:
                    continue

                feed = ParquetDataFeed(Symbol(sym), Timeframe.DAY, store, data_path)
                runner = (
                    BacktestRunner(sym, period_start, period_end)
                    .strategy(BollingerRevertStrategy())
                    .cash(100000.0)
                )
                result = runner.run(feed)
                evaluator = BacktestEvaluator()
                report = evaluator.evaluate(result)

                print(
                    f"  {sym}: 收益={report.total_return:>+7.2f}% "
                    f"回撤={report.max_drawdown:>6.2f}% "
                    f"胜率={report.win_rate:>5.1f}% "
                    f"评级={report.grade}"
                )
            except Exception as e:
                print(f"  {sym}: {e}")


if __name__ == "__main__":
    walk_forward_test()
    param_robustness_test()
