"""TradingEngine — 统一运行入口。

根据环境模式运行策略：
- Backtest：委托 BacktestEngine，返回 BacktestResult
- Paper/Live：事件循环持续运行，直到 stop() 或收盘

依赖约束（architecture §5）：
    execution 可依赖所有模块。

使用方式::

    from qs.execution.environment import Environment, EnvironmentConfig, EnvironmentMode
    from qs.execution.trading_engine import TradingEngine

    config = EnvironmentConfig(mode=EnvironmentMode.PAPER, symbols=["600519"])
    env = Environment(config)
    engine = TradingEngine(env, my_strategy)
    engine.run()  # 持续运行直到 stop 或收盘
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, cast

from qs.broker.broker import Broker
from qs.execution.environment import Environment, EnvironmentMode
from qs.market.types import MarketData
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.view import PortfolioView
from qs.risk.base import RiskManager
from qs.strategy.base import Strategy

if TYPE_CHECKING:
    from qs.backtest.types import BacktestResult

logger = logging.getLogger(__name__)

__all__ = ["TradingEngine"]


class TradingEngine:
    """统一引擎：根据环境运行策略。

    Backtest 模式：委托 BacktestEngine.run()，返回 BacktestResult。
    Paper/Live 模式：事件循环，持续消费 DataFeed 直到停止。
    """

    def __init__(self, env: Environment, strategy: Strategy) -> None:
        self._env = env
        self._strategy = strategy
        self._stopped = False

    def run(self) -> BacktestResult | None:
        """运行引擎。

        Returns:
            Backtest 模式返回 BacktestResult；Paper/Live 模式返回 None。
        """
        if self._env.mode == EnvironmentMode.BACKTEST:
            return cast("BacktestResult", self._env.run_backtest(self._strategy))
        self._run_paper_live()
        return None

    def stop(self) -> None:
        """停止引擎（Paper/Live 模式用）。"""
        self._stopped = True
        self._env.stop()

    def _run_paper_live(self) -> None:
        """Paper/Live 模式：事件循环消费 DataFeed。"""
        portfolio = self._env.create_portfolio()
        broker = self._env.create_broker()
        risk_mgr = self._env.create_risk_manager()

        self._strategy._portfolio_view = PortfolioView(portfolio)
        self._strategy.on_start()

        try:
            self._event_loop(portfolio, broker, risk_mgr)
        finally:
            self._strategy.on_finish()

    def _event_loop(
        self,
        portfolio: Portfolio,
        broker: Broker,
        risk_mgr: RiskManager,
    ) -> None:
        """核心事件循环：每个 bar → 更新市值 → 风控 → 策略 → 下单。

        Args:
            portfolio: Portfolio 实例。
            broker: Broker 实例。
            risk_mgr: RiskManager 实例。
        """
        bars_processed = 0

        # 通过 Environment 获取 bars（Paper 模式从 scan_bars 获取）
        bars = self._get_bars()
        if not bars:
            logger.info("无可用 bars，退出")
            return

        for bar in bars:
            if self._stopped:
                break

            portfolio.update_market_price(bar.symbol, bar.close)

            if risk_mgr.should_stop(portfolio):
                logger.warning("风控触发，停止运行")
                break

            self._strategy._current_bar = bar
            self._strategy.on_bar(bar)

            for signal in self._strategy.drain_signals():
                order = risk_mgr.check(signal, portfolio, bar.close)
                if order is None:
                    continue
                trade = broker.submit(order, bar)
                portfolio.apply_trade(trade)
                portfolio.update_market_price(bar.symbol, bar.close)

            bars_processed += 1

        logger.info("处理 %d 根 bar", bars_processed)

    def _get_bars(self) -> list[MarketData]:
        """获取 bars 列表。

        Paper/Live 模式通过 PaperEngine 的 scan_bars 获取。
        当前实现：使用 Environment 的配置加载数据。
        """
        from qs.market.feed import ParquetDataFeed
        from qs.market.types import Timeframe
        from qs.storage.parquet_store import ParquetStore
        from qs.storage.paths import StoragePath

        config = self._env._config
        if not config.symbols:
            return []

        paths = StoragePath()
        store = ParquetStore()
        all_bars: list[MarketData] = []

        for sym in config.symbols:
            data_path = paths.raw_parquet(sym, "day")
            if not data_path.exists():
                continue
            feed = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)
            for bar in feed:
                all_bars.append(bar)

        # 按时间排序
        all_bars.sort(key=lambda b: b.timestamp)
        return all_bars
