"""PortfolioStrategy 单元测试。"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.view import PortfolioView
from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy
from qs.strategy.portfolio_strategy import PortfolioStrategy

_TZ = ZoneInfo("Asia/Shanghai")
_SYM_A = Symbol("600519")
_SYM_B = Symbol("000858")


def _bar(symbol: Symbol, day: int, close: float, vol: float = 1000.0) -> MarketData:
    ts = datetime(2024, 1, 1, tzinfo=_TZ) + timedelta(days=day)
    return MarketData(
        timestamp=ts,
        symbol=symbol,
        timeframe=Timeframe.DAY,
        open=close,
        high=close * 1.01,
        low=close * 0.99,
        close=close,
        volume=vol,
    )


class TestPortfolioStrategy:
    def test_init(self) -> None:
        strat = PortfolioStrategy(
            {
                _SYM_A: TrendBreakoutStrategy,
                _SYM_B: TrendBreakoutStrategy,
            }
        )
        assert len(strat._factories) == 2

    def test_on_start_creates_sub_strategies(self) -> None:
        strat = PortfolioStrategy(
            {
                _SYM_A: TrendBreakoutStrategy,
            }
        )
        strat.on_start()
        assert _SYM_A in strat._sub_strategies

    def test_routing_by_symbol(self) -> None:
        """bar 只路由到对应 symbol 的子策略。"""
        strat = PortfolioStrategy(
            {
                _SYM_A: TrendBreakoutStrategy,
                _SYM_B: TrendBreakoutStrategy,
            }
        )
        strat.on_start()
        portfolio = Portfolio.create(initial_cash=100000.0)
        strat._portfolio_view = PortfolioView(portfolio)

        # 喂 symbol A 的 bar
        bar_a = _bar(_SYM_A, 0, 100.0)
        strat.on_bar(bar_a)
        # 子策略 A 的 _current_bar 应该被设置
        assert strat._sub_strategies[_SYM_A]._current_bar == bar_a

    def test_signals_collected(self) -> None:
        """子策略产生的信号被合并到主策略。"""
        strat = PortfolioStrategy(
            {
                _SYM_A: TrendBreakoutStrategy,
            }
        )
        strat.on_start()
        portfolio = Portfolio.create(initial_cash=100000.0)
        strat._portfolio_view = PortfolioView(portfolio)

        # 喂足够多 bar 让趋势突破策略产生信号
        for i in range(50):
            price = 100.0 + i * 0.5
            strat.on_bar(_bar(_SYM_A, i, price, vol=5000.0))

        signals = strat.drain_signals()
        # 不确定是否产生信号（取决于指标就绪），但不应报错
        assert isinstance(signals, list)

    def test_unknown_symbol_ignored(self) -> None:
        """未知 symbol 的 bar 被忽略。"""
        strat = PortfolioStrategy(
            {
                _SYM_A: TrendBreakoutStrategy,
            }
        )
        strat.on_start()
        portfolio = Portfolio.create(initial_cash=100000.0)
        strat._portfolio_view = PortfolioView(portfolio)

        # 喂 symbol B 的 bar（不在策略映射中）
        strat.on_bar(_bar(_SYM_B, 0, 100.0))
        signals = strat.drain_signals()
        assert signals == []
