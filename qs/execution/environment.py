"""Environment — 运行环境抽象。

根据模式（Backtest/Paper/Live）自动装配 DataFeed/Clock/Broker/RiskManager/Portfolio。
同一份 Strategy 代码，切环境即可从回测切换到模拟盘/实盘。

依赖约束（architecture §5）：
    execution 可依赖所有模块。

使用方式::

    from qs.execution.environment import Environment, EnvironmentMode, EnvironmentConfig

    config = EnvironmentConfig(
        mode=EnvironmentMode.BACKTEST,
        symbols=["600519"],
        start="2023-01-01",
        end="2025-12-31",
    )
    env = Environment(config)
    result = env.run(my_strategy)
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import TYPE_CHECKING

from qs.broker.broker import Broker, SimulatedBroker
from qs.broker.fees import FeeModel
from qs.broker.slippage import FixedSlippage
from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio
from qs.risk.base import RiskManager
from qs.risk.basic import BasicRiskManager, RiskRules
from qs.strategy.base import Strategy

if TYPE_CHECKING:
    from qs.market.feed import DataFeed

__all__ = ["Environment", "EnvironmentConfig", "EnvironmentMode"]


class EnvironmentMode(Enum):
    """运行环境模式。"""

    BACKTEST = "backtest"
    PAPER = "paper"
    LIVE = "live"


class EnvironmentConfig:
    """运行环境配置。

    Attributes:
        mode: 运行模式。
        symbols: 标的列表。
        start: 起始日期（回测模式必填）。
        end: 结束日期（回测模式必填）。
        initial_cash: 初始资金。
        commission_rate: 佣金费率。
        stamp_duty_rate: 印花税费率。
        slippage_rate: 滑点费率。
    """

    def __init__(
        self,
        mode: EnvironmentMode,
        symbols: list[str],
        start: str | None = None,
        end: str | None = None,
        initial_cash: float = 100000.0,
        commission_rate: float = 0.0003,
        stamp_duty_rate: float = 0.001,
        slippage_rate: float = 0.001,
    ) -> None:
        self.mode = mode
        self.symbols = [Symbol(s) for s in symbols]
        self.start = date.fromisoformat(start) if start else None
        self.end = date.fromisoformat(end) if end else None
        self.initial_cash = initial_cash
        self.commission_rate = commission_rate
        self.stamp_duty_rate = stamp_duty_rate
        self.slippage_rate = slippage_rate

    def validate(self) -> None:
        """校验配置合法性。"""
        if not self.symbols:
            raise ValueError("至少需要一个 symbol")
        if self.mode == EnvironmentMode.BACKTEST and (self.start is None or self.end is None):
            raise ValueError("回测模式必须指定 start 和 end")


class Environment:
    """运行环境：根据模式装配组件并执行策略。

    Backtest 模式：使用 ParquetDataFeed + SimulatedClock + SimulatedBroker。
    Paper 模式：使用 LiveDataFeed + SystemClock + SimulatedBroker。
    Live 模式：使用 LiveDataFeed + SystemClock + LiveBroker（Phase 3 后期）。
    """

    def __init__(self, config: EnvironmentConfig) -> None:
        config.validate()
        self._config = config
        self._stopped = False

    @property
    def mode(self) -> EnvironmentMode:
        return self._config.mode

    def create_broker(self) -> Broker:
        """创建撮合器。"""
        return SimulatedBroker(
            FixedSlippage(rate=self._config.slippage_rate),
            FeeModel(
                commission_rate=self._config.commission_rate,
                stamp_duty_rate=self._config.stamp_duty_rate,
            ),
        )

    def create_risk_manager(self) -> RiskManager:
        """创建风控管理器。"""
        return BasicRiskManager(RiskRules())

    def create_portfolio(self) -> Portfolio:
        """创建投资组合。"""
        return Portfolio.create(initial_cash=self._config.initial_cash)

    def stop(self) -> None:
        """停止运行（Paper/Live 模式用）。"""
        self._stopped = True

    def run_backtest(self, strategy: Strategy) -> object:
        """执行回测（仅 Backtest 模式）。

        Args:
            strategy: 策略实例。

        Returns:
            BacktestResult。
        """
        from qs.backtest.engine import BacktestEngine
        from qs.backtest.types import BacktestConfig

        if self.mode != EnvironmentMode.BACKTEST:
            raise ValueError("run_backtest 仅支持 BACKTEST 模式")

        assert self._config.start is not None
        assert self._config.end is not None

        config = BacktestConfig(
            symbol=self._config.symbols[0],
            symbols=tuple(self._config.symbols),
            start_date=self._config.start,
            end_date=self._config.end,
            initial_cash=self._config.initial_cash,
            commission_rate=self._config.commission_rate,
            stamp_duty_rate=self._config.stamp_duty_rate,
            slippage_rate=self._config.slippage_rate,
        )

        # 构建 DataFeed
        data_feed = self._create_backtest_feed()

        engine = BacktestEngine(
            config=config,
            data_feed=data_feed,
            strategy=strategy,
            risk_manager=self.create_risk_manager(),
            broker=self.create_broker(),
            portfolio=self.create_portfolio(),
        )
        return engine.run()

    def _create_backtest_feed(self) -> DataFeed:
        """创建回测模式的 DataFeed。"""
        from qs.market.feed import ParquetDataFeed
        from qs.market.multi_feed import MultiDataFeed
        from qs.market.types import Timeframe
        from qs.storage.parquet_store import ParquetStore
        from qs.storage.paths import StoragePath

        assert self._config.start is not None
        assert self._config.end is not None

        paths = StoragePath()
        store = ParquetStore()

        if len(self._config.symbols) == 1:
            sym = self._config.symbols[0]
            data_path = paths.raw_parquet(sym, "day")
            return ParquetDataFeed(sym, Timeframe.DAY, store, data_path)

        from qs.market.feed import DataFeed  # noqa: F401 — type annotation

        feeds: dict[Symbol, DataFeed] = {}
        for sym in self._config.symbols:
            data_path = paths.raw_parquet(sym, "day")
            if data_path.exists():
                feeds[sym] = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)

        if not feeds:
            raise ValueError("无可用数据文件")

        return MultiDataFeed(feeds)
