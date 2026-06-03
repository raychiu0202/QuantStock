"""T7.1.1~T7.1.2: run_backtest() 一站式函数 + BacktestRunner Builder。

装配所有组件 → 跑引擎 → 出报告 → 返回结果。

依赖约束（architecture §5）：
    execution 可依赖所有模块（这是它的工作——组装）。
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from qs.backtest.engine import BacktestEngine
from qs.backtest.types import BacktestConfig, BacktestResult
from qs.broker.broker import SimulatedBroker
from qs.broker.fees import FeeModel
from qs.broker.slippage import FixedSlippage
from qs.commons.types import Symbol
from qs.market.feed import DataFeed
from qs.portfolio.portfolio import Portfolio
from qs.reporting.reporter import Reporter
from qs.risk.basic import BasicRiskManager, RiskRules
from qs.strategy.base import Strategy

__all__ = ["BacktestRunner", "run_backtest"]


def run_backtest(
    config: BacktestConfig,
    strategy: Strategy,
    data_feed: DataFeed,
    reporter: Reporter | None = None,
    output_dir: Path | None = None,
) -> BacktestResult:
    """一站式回测：装配组件 → 跑引擎 → 出报告 → 返回结果。

    Args:
        config: 回测配置。
        strategy: 策略实例。
        data_feed: 数据馈送器。
        reporter: 报告生成器（可选）。
        output_dir: 报告输出目录（可选，配合 reporter 使用）。

    Returns:
        BacktestResult。
    """
    # 1. 装配默认组件
    portfolio = Portfolio.create(initial_cash=config.initial_cash)
    risk_manager = BasicRiskManager(RiskRules())
    broker = SimulatedBroker(
        FixedSlippage(rate=config.slippage_rate),
        FeeModel(
            commission_rate=config.commission_rate,
            stamp_duty_rate=config.stamp_duty_rate,
        ),
    )

    # 2. 创建引擎并运行
    engine = BacktestEngine(
        config=config,
        data_feed=data_feed,
        strategy=strategy,
        risk_manager=risk_manager,
        broker=broker,
        portfolio=portfolio,
    )
    result = engine.run()

    # 3. 生成报告（如果提供了 reporter）
    if reporter is not None and output_dir is not None:
        reporter.generate(result, output_dir)

    return result


class BacktestRunner:
    """Builder 模式，便于 Notebook 调参。

    使用方式::

        result = (
            BacktestRunner("510300", "2020-01-01", "2024-12-31")
            .strategy(MACrossStrategy(5, 20))
            .cash(500000)
            .run(feed)
        )
    """

    def __init__(self, symbol: str, start: str, end: str) -> None:
        self._symbol = Symbol(symbol)
        self._start = date.fromisoformat(start)
        self._end = date.fromisoformat(end)
        self._strategy: Strategy | None = None
        self._initial_cash: float = 100000.0
        self._commission_rate: float = 0.0003
        self._stamp_duty_rate: float = 0.001
        self._slippage_rate: float = 0.001
        self._reporter: Reporter | None = None
        self._output_dir: Path | None = None

    def strategy(self, strategy: Strategy) -> BacktestRunner:
        self._strategy = strategy
        return self

    def cash(self, amount: float) -> BacktestRunner:
        self._initial_cash = amount
        return self

    def fees(self, commission: float, stamp_duty: float) -> BacktestRunner:
        self._commission_rate = commission
        self._stamp_duty_rate = stamp_duty
        return self

    def slippage(self, rate: float) -> BacktestRunner:
        self._slippage_rate = rate
        return self

    def reporter(self, reporter: Reporter, output_dir: Path) -> BacktestRunner:
        self._reporter = reporter
        self._output_dir = output_dir
        return self

    def run(self, data_feed: DataFeed) -> BacktestResult:
        """构建配置并执行回测。"""
        if self._strategy is None:
            raise ValueError("必须设置 strategy")

        config = BacktestConfig(
            symbol=self._symbol,
            start_date=self._start,
            end_date=self._end,
            initial_cash=self._initial_cash,
            commission_rate=self._commission_rate,
            stamp_duty_rate=self._stamp_duty_rate,
            slippage_rate=self._slippage_rate,
        )
        return run_backtest(
            config=config,
            strategy=self._strategy,
            data_feed=data_feed,
            reporter=self._reporter,
            output_dir=self._output_dir,
        )
