"""T6.1.1: Reporter 抽象 + CsvReporter。

CsvReporter 输出 trades.csv 和 equity.csv，编码 UTF-8 BOM（兼容 Excel）。

依赖约束（architecture §5）：
    reporting 可依赖 commons + portfolio + storage + backtest。
"""

from __future__ import annotations

import csv
from abc import ABC, abstractmethod
from pathlib import Path

from qs.backtest.types import BacktestResult

__all__ = ["CsvReporter", "Reporter"]

_BOM = "\ufeff"

_TRADES_HEADER = [
    "order_id",
    "timestamp",
    "symbol",
    "side",
    "price",
    "quantity",
    "commission",
    "stamp_duty",
]

_EQUITY_HEADER = [
    "timestamp",
    "cash",
    "position_value",
    "total_equity",
    "unrealized_pnl",
    "realized_pnl",
]


class Reporter(ABC):
    """报告生成器抽象基类。"""

    @abstractmethod
    def generate(self, result: BacktestResult, output_dir: Path) -> Path:
        """生成报告。

        Args:
            result: 回测结果。
            output_dir: 输出目录。

        Returns:
            报告输出目录。
        """


class CsvReporter(Reporter):
    """CSV 报告：trades.csv + equity.csv。"""

    def generate(self, result: BacktestResult, output_dir: Path) -> Path:
        """生成 trades.csv 和 equity.csv。"""
        output_dir.mkdir(parents=True, exist_ok=True)
        self._write_trades(result, output_dir / "trades.csv")
        self._write_equity(result, output_dir / "equity.csv")
        return output_dir

    def _write_trades(self, result: BacktestResult, path: Path) -> None:
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(_TRADES_HEADER)
            for trade in result.portfolio.trades:
                writer.writerow(
                    [
                        trade.order_id,
                        trade.timestamp.isoformat(),
                        trade.symbol,
                        trade.side,
                        f"{trade.price:.4f}",
                        trade.quantity,
                        f"{trade.commission:.4f}",
                        f"{trade.stamp_duty:.4f}",
                    ]
                )

    def _write_equity(self, result: BacktestResult, path: Path) -> None:
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(_EQUITY_HEADER)
            for snap in result.portfolio.equity_curve:
                writer.writerow(
                    [
                        snap.timestamp.isoformat(),
                        f"{snap.cash:.2f}",
                        f"{snap.position_value:.2f}",
                        f"{snap.total_equity:.2f}",
                        f"{snap.unrealized_pnl:.2f}",
                        f"{snap.realized_pnl:.2f}",
                    ]
                )
