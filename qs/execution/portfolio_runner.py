"""PortfolioRunner — 多品种组合回测 Builder。

装配 MultiDataFeed + PortfolioStrategy + 共享 Portfolio → 跑引擎 → 返回结果。

使用方式::

    result = (
        PortfolioRunner(["600519", "000858"], "2023-01-01", "2025-12-31")
        .strategy_factory(TrendBreakoutStrategy)
        .cash(300000)
        .run()
    )
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from qs.backtest.engine import BacktestEngine
from qs.backtest.types import BacktestConfig, BacktestResult
from qs.broker.broker import SimulatedBroker
from qs.broker.fees import FeeModel
from qs.broker.slippage import FixedSlippage
from qs.commons.types import Symbol
from qs.market.feed import DataFeed
from qs.market.multi_feed import MultiDataFeed
from qs.market.types import Timeframe
from qs.portfolio.portfolio import Portfolio
from qs.risk.basic import BasicRiskManager, RiskRules
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath
from qs.strategy.base import Strategy
from qs.strategy.portfolio_strategy import PortfolioStrategy

__all__ = ["PortfolioRunner"]


class PortfolioRunner:
    """多品种组合回测 Builder。

    使用方式::

        result = (
            PortfolioRunner(["600519", "000858"], "2023-01-01", "2025-12-31")
            .strategy_factory(TrendBreakoutStrategy)
            .cash(300000)
            .run()
        )
    """

    def __init__(self, symbols: list[str], start: str, end: str) -> None:
        self._symbols = [Symbol(s) for s in symbols]
        self._start = date.fromisoformat(start)
        self._end = date.fromisoformat(end)
        self._strategy_factory: Callable[[], Strategy] | None = None
        self._initial_cash: float = 100000.0
        self._commission_rate: float = 0.0003
        self._stamp_duty_rate: float = 0.001
        self._slippage_rate: float = 0.001

    def strategy_factory(self, factory: Callable[[], Strategy]) -> PortfolioRunner:
        """设置策略工厂（每个品种独立实例）。"""
        self._strategy_factory = factory
        return self

    def cash(self, amount: float) -> PortfolioRunner:
        self._initial_cash = amount
        return self

    def fees(self, commission: float, stamp_duty: float) -> PortfolioRunner:
        self._commission_rate = commission
        self._stamp_duty_rate = stamp_duty
        return self

    def slippage(self, rate: float) -> PortfolioRunner:
        self._slippage_rate = rate
        return self

    def run(self) -> BacktestResult:
        """构建多品种回测并执行。"""
        if self._strategy_factory is None:
            raise ValueError("必须设置 strategy_factory")
        if not self._symbols:
            raise ValueError("至少需要一个 symbol")

        # 构建 MultiDataFeed
        paths = StoragePath()
        store = ParquetStore()
        feeds: dict[Symbol, DataFeed] = {}
        for sym in self._symbols:
            data_path = paths.raw_parquet(sym, "day")
            if not data_path.exists():
                continue
            feeds[sym] = _load_feed(sym, store, data_path)

        if not feeds:
            raise ValueError("无可用数据")

        multi_feed = MultiDataFeed(feeds)

        # 构建 PortfolioStrategy
        factories = {sym: self._strategy_factory for sym in feeds}
        portfolio_strategy = PortfolioStrategy(factories)

        # 装配
        config = BacktestConfig(
            symbol=self._symbols[0],
            symbols=tuple(feeds.keys()),
            start_date=self._start,
            end_date=self._end,
            initial_cash=self._initial_cash,
            commission_rate=self._commission_rate,
            stamp_duty_rate=self._stamp_duty_rate,
            slippage_rate=self._slippage_rate,
        )

        portfolio = Portfolio.create(initial_cash=self._initial_cash)
        risk_manager = BasicRiskManager(RiskRules())
        broker = SimulatedBroker(
            FixedSlippage(rate=self._slippage_rate),
            FeeModel(
                commission_rate=self._commission_rate,
                stamp_duty_rate=self._stamp_duty_rate,
            ),
        )

        engine = BacktestEngine(
            config=config,
            data_feed=multi_feed,
            strategy=portfolio_strategy,
            risk_manager=risk_manager,
            broker=broker,
            portfolio=portfolio,
        )
        return engine.run()


def _load_feed(sym: Symbol, store: ParquetStore, data_path) -> DataFeed:
    """加载数据 feed。"""
    from qs.market.feed import ParquetDataFeed

    return ParquetDataFeed(sym, Timeframe.DAY, store, data_path)
