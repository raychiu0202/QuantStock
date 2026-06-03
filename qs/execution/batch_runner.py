"""BatchRunner — 批量回测：筛选 → 下载 → 回测 → 汇总。

支持两种模式：
1. 手动指定标的列表（symbols）
2. 自动筛选（screen → 调用 StockScreener）

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

import csv
import time
from dataclasses import dataclass
from pathlib import Path

from qs.backtest.types import BacktestResult
from qs.commons.types import Symbol
from qs.execution.runner import BacktestRunner
from qs.market.feed import ParquetDataFeed
from qs.market.loaders.baostock_loader import BaoStockDataLoader
from qs.market.screener import StockScreener
from qs.market.types import Timeframe
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath
from qs.storage.validator import DataValidator
from qs.strategy.base import Strategy

__all__ = ["BatchResult", "BatchRunner"]


@dataclass(frozen=True)
class BatchResult:
    """单只标的的批量回测结果。"""

    symbol: str
    total_return: float
    max_drawdown: float
    num_trades: int
    win_rate: float
    annual_return: float


def _extract_metrics(result: BacktestResult) -> BatchResult:
    """从 BacktestResult 提取关键指标。"""
    pf = result.portfolio
    initial = pf.initial_cash
    final = pf.current_equity
    total_return = (final / initial - 1) * 100

    # 最大回撤
    max_dd = 0.0
    peak = initial
    for snap in pf.equity_curve:
        if snap.total_equity > peak:
            peak = snap.total_equity
        dd = (peak - snap.total_equity) / peak * 100
        if dd > max_dd:
            max_dd = dd

    # 胜率
    sells = [t for t in pf.trades if t.side == "sell"]
    wins = 0
    for i, sell in enumerate(sells):
        # 找对应的买入
        buys = [t for t in pf.trades if t.side == "buy"]
        if i < len(buys):
            buy_cost = buys[i].price * buys[i].quantity + buys[i].commission
            sell_rev = sell.price * sell.quantity - sell.commission - sell.stamp_duty
            if sell_rev > buy_cost:
                wins += 1
    win_rate = (wins / len(sells) * 100) if sells else 0.0

    # 年化收益
    days = result.bars_processed
    annual_ret = ((final / initial) ** (245 / days) - 1) * 100 if days > 0 else 0.0

    return BatchResult(
        symbol=str(result.config.symbol),
        total_return=round(total_return, 2),
        max_drawdown=round(max_dd, 2),
        num_trades=len(pf.trades),
        win_rate=round(win_rate, 2),
        annual_return=round(annual_ret, 2),
    )


class BatchRunner:
    """批量回测 Builder。

    使用方式::

        results = (
            BatchRunner("2024-01-01", "2025-12-31", strategy).symbols(["603986", "000001"]).run()
        )
    """

    def __init__(self, start: str, end: str, strategy: Strategy) -> None:
        self._start = start
        self._end = end
        self._strategy = strategy
        self._symbol_list: list[str] | None = None
        self._screener: StockScreener | None = None
        self._output_dir: Path | None = None
        self._cash: float = 100000.0

    def symbols(self, symbols: list[str]) -> BatchRunner:
        """手动指定标的列表。"""
        self._symbol_list = symbols
        return self

    def screen(self, screener: StockScreener) -> BatchRunner:
        """使用 StockScreener 自动筛选。"""
        self._screener = screener
        return self

    def output_dir(self, path: Path) -> BatchRunner:
        """设置输出目录。"""
        self._output_dir = path
        return self

    def cash(self, amount: float) -> BatchRunner:
        """设置初始资金。"""
        self._cash = amount
        return self

    def run(self) -> list[BatchResult]:
        """执行批量回测，返回结果列表（按 total_return 降序）。"""
        # 1. 确定标的列表
        targets = self._resolve_targets()

        # 2. 逐个下载 + 回测
        results: list[BatchResult] = []
        paths = StoragePath()
        store = ParquetStore()
        validator = DataValidator()

        for i, item in enumerate(targets):
            symbol = item if isinstance(item, str) else item.symbol
            sym = Symbol(symbol) if isinstance(symbol, str) else symbol
            sym_str = str(sym)

            try:
                # 下载数据
                loader = BaoStockDataLoader(store, validator)
                start_fmt = self._start.replace("-", "")
                end_fmt = self._end.replace("-", "")
                data_path = paths.raw_parquet(sym, "day")

                if not data_path.exists():
                    loader.download_and_store(
                        sym_str,
                        Timeframe.DAY,
                        start_fmt,
                        end_fmt,
                        data_path,
                    )
                    time.sleep(0.3)

                # 加载数据
                feed = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)
                bars = list(feed)
                if not bars:
                    print(f"  [{i + 1}/{len(targets)}] {sym_str}: 无数据，跳过")
                    continue

                # 重建 feed
                feed = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)

                # 跑回测
                runner = (
                    BacktestRunner(sym_str, self._start, self._end)
                    .strategy(self._strategy)
                    .cash(self._cash)
                )
                result = runner.run(feed)
                metrics = _extract_metrics(result)
                results.append(metrics)

                print(
                    f"  [{i + 1}/{len(targets)}] {sym_str}: "
                    f"收益={metrics.total_return:+.2f}%, "
                    f"回撤={metrics.max_drawdown:.2f}%, "
                    f"交易={metrics.num_trades}笔"
                )

            except Exception as e:
                print(f"  [{i + 1}/{len(targets)}] {sym_str}: 失败 ({e})")

        # 3. 排序
        results.sort(key=lambda r: r.total_return, reverse=True)

        # 4. 输出汇总 CSV
        if self._output_dir is not None:
            self._save_summary(results)

        return results

    def _resolve_targets(self) -> list[str]:
        """解析标的列表。"""
        if self._symbol_list is not None:
            return self._symbol_list
        if self._screener is not None:
            print("正在筛选候选标的...")
            candidates = self._screener.screen()
            print(f"筛选完成，共 {len(candidates)} 只候选标的")
            return [str(c.symbol) for c in candidates]
        raise ValueError("必须通过 symbols() 或 screen() 指定标的")

    def _save_summary(self, results: list[BatchResult]) -> None:
        """保存汇总 CSV。"""
        assert self._output_dir is not None
        self._output_dir.mkdir(parents=True, exist_ok=True)
        csv_path = self._output_dir / "batch_summary.csv"

        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "symbol",
                    "total_return%",
                    "max_drawdown%",
                    "num_trades",
                    "win_rate%",
                    "annual_return%",
                ]
            )
            for r in results:
                writer.writerow(
                    [
                        r.symbol,
                        r.total_return,
                        r.max_drawdown,
                        r.num_trades,
                        r.win_rate,
                        r.annual_return,
                    ]
                )

        print(f"汇总报告 → {csv_path}")
