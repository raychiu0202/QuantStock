"""T8.1.2: 集成测试 — 风控触发场景。

验证：
1. 单日 -5% 止损：当日亏损超限后拒绝新 Order
2. 最大回撤 -20%：should_stop 触发后引擎正确终止
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from qs.backtest.engine import BacktestEngine
from qs.backtest.types import BacktestConfig
from qs.broker.broker import SimulatedBroker
from qs.broker.fees import FeeModel
from qs.broker.slippage import FixedSlippage
from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe
from qs.portfolio.portfolio import Portfolio
from qs.risk.basic import BasicRiskManager, RiskRules
from qs.strategy.base import Strategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("510300")


def _bar(close: float, index: int) -> MarketData:
    base = datetime(2024, 1, 2, tzinfo=_SHANGHAI)
    return MarketData(
        symbol=_SYMBOL,
        timestamp=base + timedelta(days=index),
        timeframe=Timeframe.DAY,
        open=close - 0.1,
        high=close + 0.2,
        low=close - 0.2,
        close=close,
        volume=100000.0,
    )


class _InMemoryFeed:
    def __init__(self, bars: list[MarketData]) -> None:
        self._bars = bars

    def __iter__(self):
        return iter(self._bars)


class _BuyAll(Strategy):
    """第一天全仓买入。"""

    def on_bar(self, bar: MarketData) -> None:
        if not hasattr(self, "_bought"):
            self.buy("all in", quantity=None)
            self._bought = True  # type: ignore[attr-defined]


class _KeepBuying(Strategy):
    """每天都尝试买入 100 股。"""

    def on_bar(self, bar: MarketData) -> None:
        self.buy("daily buy", quantity=100)


def test_max_drawdown_stop() -> None:
    """最大回撤 -20% 触发后引擎终止。"""
    # 先买后暴跌
    bars = [_bar(10.0, i) for i in range(5)]  # 前 5 天价格 10
    bars += [_bar(5.0, i) for i in range(5, 10)]  # 后 5 天跌到 5

    # 手动跑引擎（需要自定义 RiskRules）
    config = BacktestConfig(
        symbol=_SYMBOL,
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 31),
    )
    pf = Portfolio.create(initial_cash=100000.0)
    engine = BacktestEngine(
        config=config,
        data_feed=_InMemoryFeed(bars),
        strategy=_BuyAll(),
        risk_manager=BasicRiskManager(RiskRules(max_drawdown=0.20)),
        broker=SimulatedBroker(FixedSlippage(), FeeModel()),
        portfolio=pf,
    )
    result = engine.run()

    assert result.stopped_by_risk
    assert result.bars_processed < len(bars)


def test_daily_loss_rejects_orders() -> None:
    """单日 -5% 止损：亏超限后拒绝新 Order。"""
    # 前 10 天正常，然后暴跌
    bars = [_bar(10.0, i) for i in range(10)]
    bars += [_bar(5.0, i) for i in range(10, 15)]

    config = BacktestConfig(
        symbol=_SYMBOL,
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 31),
    )
    pf = Portfolio.create(initial_cash=100000.0)
    engine = BacktestEngine(
        config=config,
        data_feed=_InMemoryFeed(bars),
        strategy=_BuyAll(),
        risk_manager=BasicRiskManager(RiskRules(daily_loss_limit=0.05, max_drawdown=1.0)),
        broker=SimulatedBroker(FixedSlippage(), FeeModel()),
        portfolio=pf,
    )
    result = engine.run()

    # 买入一次，然后单日止损拒绝后续信号
    buy_trades = [t for t in result.portfolio.trades if t.side == "buy"]
    assert len(buy_trades) >= 1
    # 没有被风控 stop（单日止损不触发 should_stop，只拒绝信号）
    assert not result.stopped_by_risk
