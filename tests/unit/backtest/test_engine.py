"""T5.1.2: BacktestEngine 主循环单元测试。"""

from __future__ import annotations

from datetime import date, datetime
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


def _bar(close: float, day: int) -> MarketData:
    return MarketData(
        symbol=_SYMBOL,
        timestamp=datetime(2024, 1, day, tzinfo=_SHANGHAI),
        timeframe=Timeframe.DAY,
        open=close - 0.1,
        high=close + 0.2,
        low=close - 0.2,
        close=close,
        volume=100000.0,
    )


class _FakeDataFeed:
    """简易数据馈送器，返回预设 bar 列表。"""

    def __init__(self, bars: list[MarketData]) -> None:
        self._bars = bars

    def __iter__(self):
        return iter(self._bars)


class _BuyOnBar1Strategy(Strategy):
    """第 1 根 bar 买入，第 3 根 bar 卖出。"""

    def __init__(self) -> None:
        super().__init__()
        self._bar_count = 0

    def on_bar(self, bar: MarketData) -> None:
        self._bar_count += 1
        if self._bar_count == 1:
            self.buy("first bar buy", quantity=100)
        elif self._bar_count == 3:
            self.sell("third bar sell", quantity=100)


class _EmptyStrategy(Strategy):
    """空策略，不产生信号。"""

    def on_bar(self, bar: MarketData) -> None:
        pass


def _make_bars(count: int, close: float = 10.0) -> list[MarketData]:
    return [_bar(close, day=i) for i in range(1, count + 1)]


def _make_engine(
    bars: list[MarketData],
    strategy: Strategy | None = None,
    risk_rules: RiskRules | None = None,
    initial_cash: float = 100000.0,
) -> BacktestEngine:
    """快速构建引擎。"""
    config = BacktestConfig(
        symbol=_SYMBOL,
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 31),
    )
    return BacktestEngine(
        config=config,
        data_feed=_FakeDataFeed(bars),
        strategy=strategy or _EmptyStrategy(),
        risk_manager=BasicRiskManager(risk_rules or RiskRules()),
        broker=SimulatedBroker(FixedSlippage(), FeeModel()),
        portfolio=Portfolio.create(initial_cash=initial_cash),
    )


class TestEmptyRun:
    def test_returns_result(self) -> None:
        """TS-1: 用空策略跑，返回 BacktestResult。"""
        result = _make_engine(_make_bars(5)).run()
        assert result is not None
        assert result.bars_processed == 5
        assert not result.stopped_by_risk

    def test_bars_processed(self) -> None:
        """TS-2: bars_processed 正确。"""
        result = _make_engine(_make_bars(3)).run()
        assert result.bars_processed == 3


class TestFullFlow:
    def test_buy_sell_flow(self) -> None:
        """TS-3: 买卖信号完整流程。"""
        result = _make_engine(
            _make_bars(5, close=10.0),
            strategy=_BuyOnBar1Strategy(),
        ).run()
        # 应有 2 笔交易（1 买 1 卖）
        assert len(result.portfolio.trades) == 2
        assert result.portfolio.trades[0].side == "buy"
        assert result.portfolio.trades[1].side == "sell"

    def test_equity_curve_not_empty(self) -> None:
        """TS-5: equity_curve 和 trades 非空。"""
        result = _make_engine(
            _make_bars(5, close=10.0),
            strategy=_BuyOnBar1Strategy(),
        ).run()
        assert len(result.portfolio.equity_curve) == 5
        assert len(result.portfolio.trades) > 0


class TestRiskStop:
    def test_stopped_by_risk(self) -> None:
        """TS-4: 风控 stop 触发后正确终止。"""
        # 买入 9000 股 @ 10.0，然后价格跌到 5.0（回撤 > 20%）

        class _BuyAll(Strategy):
            def on_bar(self, bar: MarketData) -> None:
                if not hasattr(self, "_bought"):
                    self.buy("all in", quantity=9000)
                    self._bought = True  # type: ignore[attr-defined]

        bars = [
            _bar(10.0, 1),  # 买入
            _bar(10.0, 2),  # 持平
            _bar(10.0, 3),  # 持平
            _bar(5.0, 4),  # 暴跌 → 触发回撤止损
            _bar(5.0, 5),
        ]
        result = _make_engine(
            bars,
            strategy=_BuyAll(),
            risk_rules=RiskRules(max_drawdown=0.20),
        ).run()
        assert result.stopped_by_risk
        assert result.bars_processed < 5


class _CrashOnBar3Strategy(Strategy):
    """前 2 根 bar 买入，第 3 根 bar 抛异常，后续 bar 卖出。"""

    def __init__(self) -> None:
        super().__init__()
        self._bar_count = 0

    def on_bar(self, bar: MarketData) -> None:
        self._bar_count += 1
        if self._bar_count == 1:
            self.buy("buy", quantity=100)
        elif self._bar_count == 3:
            raise ValueError("simulated strategy error")
        elif self._bar_count == 5:
            self.sell("sell", quantity=100)


class TestStrategyException:
    def test_engine_survives_strategy_exception(self) -> None:
        """策略抛异常时引擎不崩溃，跳过该 bar 继续运行。"""
        bars = _make_bars(5, close=10.0)
        result = _make_engine(bars, strategy=_CrashOnBar3Strategy()).run()
        # 引擎完成，没有崩溃
        assert result is not None
        assert not result.stopped_by_risk
        assert result.bars_processed == 5

    def test_signals_after_exception_still_work(self) -> None:
        """异常 bar 后的信号仍正常处理。"""
        bars = _make_bars(5, close=10.0)
        result = _make_engine(bars, strategy=_CrashOnBar3Strategy()).run()
        # bar 1 买入 + bar 5 卖出 = 2 笔交易（bar 3 异常被跳过）
        assert len(result.portfolio.trades) == 2
        assert result.portfolio.trades[0].side == "buy"
        assert result.portfolio.trades[1].side == "sell"
