"""T5.1.2: BacktestEngine — 回测引擎主循环。

引擎把 DataFeed → Strategy → RiskManager → Broker → Portfolio 串起来，
遍历所有 K 线，产出 BacktestResult。

依赖约束（architecture §5）：
    backtest 可依赖所有领域模块，不可依赖 execution / reporting。
"""

from __future__ import annotations

import sys

from qs.backtest.types import BacktestConfig, BacktestResult
from qs.broker.broker import Broker
from qs.commons.logging import get_logger
from qs.market.feed import DataFeed
from qs.market.types import MarketData
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.view import PortfolioView
from qs.risk.base import RiskManager
from qs.strategy.base import Strategy

_logger = get_logger("qs.backtest.engine")

__all__ = ["BacktestEngine"]


class BacktestEngine:
    """回测引擎：把所有组件串起来跑完整回测。

    使用方式::

        engine = BacktestEngine(
            config=config,
            data_feed=feed,
            strategy=strat,
            risk_manager=rm,
            broker=broker,
            portfolio=portfolio,
        )
        result = engine.run()
    """

    def __init__(
        self,
        config: BacktestConfig,
        data_feed: DataFeed,
        strategy: Strategy,
        risk_manager: RiskManager,
        broker: Broker,
        portfolio: Portfolio,
    ) -> None:
        self._config = config
        self._data_feed = data_feed
        self._strategy = strategy
        self._risk_manager = risk_manager
        self._broker = broker
        self._portfolio = portfolio
        self._bars_processed = 0
        self._stopped_by_risk = False

        # 注入只读视图到策略
        self._strategy._portfolio_view = PortfolioView(self._portfolio)

    def run(self) -> BacktestResult:
        """主循环：遍历所有 bar，返回 BacktestResult。"""
        from datetime import datetime

        self._strategy.on_start()

        start = self._config.start_date
        end = self._config.end_date
        _prev_date = None
        _last_bar: MarketData | None = None

        for bar in self._data_feed:
            # 按日期范围过滤（跳过范围外的 bar）
            bar_date = bar.timestamp.date() if hasattr(bar.timestamp, "date") else bar.timestamp
            if bar_date < start:
                continue
            if bar_date > end:
                break

            # 快照去重：只在日期变化时 snapshot（多品种同日共享一个快照）
            if _prev_date is not None and bar_date != _prev_date and _last_bar is not None:
                self._portfolio.snapshot(_last_bar.timestamp)
                self._bars_processed += 1

            # 更新市值
            self._portfolio.update_market_price(bar.symbol, bar.close)

            # 风控检查（每根 bar 前检查）
            if self._risk_manager.should_stop(self._portfolio):
                self._stopped_by_risk = True
                self._portfolio.snapshot(bar.timestamp)
                break

            # 策略决策
            self._strategy._current_bar = bar
            try:
                self._strategy.on_bar(bar)
            except Exception:
                _logger.warning(f"策略异常，跳过 bar {bar.symbol} {bar.timestamp}")
                _prev_date = bar_date
                _last_bar = bar
                continue

            # 处理信号
            for signal in self._strategy.drain_signals():
                order = self._risk_manager.check(signal, self._portfolio, bar.close)
                if order is None:
                    continue
                trade = self._broker.submit(order, bar)
                self._portfolio.apply_trade(trade)
                # 交易后重新更新市值（确保 snapshot 正确反映持仓）
                self._portfolio.update_market_price(bar.symbol, bar.close)

            _prev_date = bar_date
            _last_bar = bar

        # 最后一个日期的快照
        if _last_bar is not None and not self._stopped_by_risk:
            self._portfolio.snapshot(_last_bar.timestamp)
            self._bars_processed += 1

        self._strategy.on_finish()

        from qs.backtest.validator import validate_backtest

        diag = validate_backtest(
            BacktestResult(
                config=self._config,
                portfolio=self._portfolio,
                bars_processed=self._bars_processed,
                stopped_by_risk=self._stopped_by_risk,
                python_version=sys.version,
                run_timestamp=datetime.now(),
            )
        )

        return BacktestResult(
            config=self._config,
            portfolio=self._portfolio,
            bars_processed=self._bars_processed,
            stopped_by_risk=self._stopped_by_risk,
            warnings=tuple(str(w) for w in diag),
            python_version=sys.version,
            run_timestamp=datetime.now(),
        )
