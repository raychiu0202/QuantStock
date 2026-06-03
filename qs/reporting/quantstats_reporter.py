"""T6.1.2: QuantStatsReporter — 基于 QuantStats 生成 HTML 报告。

先用 CsvReporter 输出 CSV，再从权益曲线计算日收益率交给 QuantStats。

依赖约束（architecture §5）：
    reporting 可依赖 commons + portfolio + storage + backtest。
"""

from __future__ import annotations

import warnings
from pathlib import Path

import pandas as pd
import quantstats as qs

from qs.backtest.types import BacktestResult
from qs.reporting.reporter import CsvReporter, Reporter

__all__ = ["QuantStatsReporter"]


class QuantStatsReporter(Reporter):
    """基于 QuantStats 生成 HTML 报告。

    使用方式::

        reporter = QuantStatsReporter()
        reporter.generate(result, Path("reports/run_001"))
    """

    def __init__(self, csv_reporter: CsvReporter | None = None) -> None:
        self._csv = csv_reporter or CsvReporter()

    def generate(self, result: BacktestResult, output_dir: Path) -> Path:
        """生成 CSV + HTML 报告。"""
        # 1. 先输出 CSV
        self._csv.generate(result, output_dir)

        # 2. 从 equity_curve 计算日收益率
        returns = self._compute_returns(result)
        if returns is None:
            return output_dir

        # 3. 输出 HTML 报告
        html_path = output_dir / "report.html"
        title = result.config.strategy_name or "qs 回测报告"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            qs.reports.html(  # type: ignore[no-untyped-call]
                returns,
                title=title,
                output=str(html_path),
                periods_per_year=244,  # A 股一年约 244 个交易日
            )
        return output_dir

    def _compute_returns(self, result: BacktestResult) -> pd.Series | None:
        """从权益曲线计算日收益率。"""
        curve = result.portfolio.equity_curve
        if len(curve) < 2:
            return None

        equity = pd.Series({snap.timestamp: snap.total_equity for snap in curve})
        returns = equity.pct_change().iloc[1:]
        # 过滤 NaN
        returns = returns.dropna()
        if len(returns) == 0:
            return None
        return returns
