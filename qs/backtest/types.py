"""T5.1.1: BacktestConfig + BacktestResult。

BacktestConfig 记录回测参数，BacktestResult 记录回测结果和可复现性元数据。

依赖约束（architecture §5）：
    backtest 可依赖所有领域模块，不可依赖 execution / reporting。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio

__all__ = ["BacktestConfig", "BacktestResult"]


@dataclass(frozen=True)
class BacktestConfig:
    """回测配置参数。

    Attributes:
        symbol: 标的代码（单品种时使用）。
        symbols: 多品种列表（组合回测时使用）。
        start_date: 回测起始日。
        end_date: 回测结束日。
        initial_cash: 初始资金。
        strategy_name: 策略名称（用于报告标题）。
        strategy_params: 策略参数（用于可复现性）。
        commission_rate: 佣金费率。
        stamp_duty_rate: 印花税费率。
        slippage_rate: 滑点比例。
    """

    symbol: Symbol
    start_date: date
    end_date: date
    symbols: tuple[Symbol, ...] = ()
    initial_cash: float = 100000.0
    strategy_name: str = ""
    strategy_params: dict[str, object] = field(default_factory=dict)
    commission_rate: float = 0.0003
    stamp_duty_rate: float = 0.001
    slippage_rate: float = 0.001


@dataclass(frozen=True)
class BacktestResult:
    """回测结果（含可复现性元数据）。

    Attributes:
        config: 回测配置。
        portfolio: 最终 Portfolio（含 equity_curve / trades）。
        bars_processed: 处理了多少根 bar。
        stopped_by_risk: 是否被风控终止。
        python_version: Python 版本（可复现性）。
        run_timestamp: 回测执行时间。
    """

    config: BacktestConfig
    portfolio: Portfolio
    bars_processed: int
    stopped_by_risk: bool = False
    warnings: tuple[str, ...] = ()
    python_version: str = ""
    run_timestamp: datetime = field(default_factory=datetime.now)
