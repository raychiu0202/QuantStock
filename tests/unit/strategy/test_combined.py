"""CombinedStrategy 单元测试。"""

from datetime import datetime, timedelta
from unittest.mock import MagicMock
from zoneinfo import ZoneInfo

from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.view import PortfolioView
from qs.strategy.builtin.combined import CombinedStrategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("600000")
_BASE = datetime(2024, 1, 1, tzinfo=_SHANGHAI)

_offset = 0


def _bar(close: float, vol: float = 1000.0) -> MarketData:
    global _offset
    _offset += 1
    ts = _BASE + timedelta(days=_offset)
    return MarketData(
        timestamp=ts,
        symbol=_SYMBOL,
        timeframe=Timeframe.DAY,
        open=close,
        high=close * 1.01,
        low=close * 0.99,
        close=close,
        volume=vol,
    )


def _make_view(equity: float = 100000.0) -> PortfolioView:
    return PortfolioView(Portfolio.create(initial_cash=equity))


def _make_view_with_position(equity: float = 100000.0, qty: int = 100) -> MagicMock:
    view = MagicMock(spec=PortfolioView)
    view.total_equity = equity
    view.cash = equity
    view.position_quantity = qty
    return view


def _feed(strat: CombinedStrategy, bar: MarketData, in_position: bool = False) -> list:
    strat._current_bar = bar
    if in_position:
        strat._portfolio_view = _make_view_with_position()
    else:
        strat._portfolio_view = _make_view()
    strat.on_bar(bar)
    return strat.drain_signals()


class TestCombinedStrategy:
    """CombinedStrategy 核心逻辑测试。"""

    def test_init(self) -> None:
        strat = CombinedStrategy()
        assert strat._tb is not None
        assert strat._br is not None

    def test_on_start(self) -> None:
        strat = CombinedStrategy()
        strat.on_start()
        # 子策略指标应该已初始化
        assert strat._tb._breakout_channel is not None
        assert strat._br._bb is not None

    def test_no_signal_before_ready(self) -> None:
        """指标未就绪前不产生信号。"""
        strat = CombinedStrategy()
        strat.on_start()
        for p in [100.0] * 5:
            signals = _feed(strat, _bar(p))
            assert not signals

    def test_position_synced_after_buy(self) -> None:
        """任一策略买入后，双方持仓状态同步。"""
        strat = CombinedStrategy()
        strat.on_start()

        # 喂足够多 bar 让指标就绪，然后产生买入信号
        prices = [100.0] * 20 + [105.0] * 20 + [100.0, 95.0, 90.0, 85.0, 80.0]
        for p in prices:
            _feed(strat, _bar(p, vol=5000.0))

        # 如果产生了买入，双方 in_position 应该同步
        if strat._tb._in_position or strat._br._in_position:
            assert strat._tb._in_position == strat._br._in_position

    def test_merge_same_direction_buy(self) -> None:
        """同方向买入取仓位更大的信号。"""
        from qs.commons.signal import Signal

        strat = CombinedStrategy()
        strat.on_start()

        s_big = Signal(
            timestamp=_BASE,
            symbol=_SYMBOL,
            direction="long",
            quantity=500,
            reason="big",
        )
        s_small = Signal(
            timestamp=_BASE,
            symbol=_SYMBOL,
            direction="long",
            quantity=200,
            reason="small",
        )
        result = strat._merge_signals([s_big], [s_small])
        assert len(result) == 1
        assert result[0].quantity == 500

    def test_merge_same_direction_sell(self) -> None:
        """同方向卖出取任一。"""
        from qs.commons.signal import Signal

        strat = CombinedStrategy()
        strat.on_start()

        s1 = Signal(
            timestamp=_BASE,
            symbol=_SYMBOL,
            direction="long",
            quantity=-100,
            reason="sell1",
        )
        s2 = Signal(
            timestamp=_BASE,
            symbol=_SYMBOL,
            direction="long",
            quantity=-100,
            reason="sell2",
        )
        result = strat._merge_signals([s1], [s2])
        assert len(result) == 1
        assert result[0].quantity < 0

    def test_merge_opposite_signals_discarded(self) -> None:
        """反方向信号（一买一卖）被丢弃。"""
        from qs.commons.signal import Signal

        strat = CombinedStrategy()
        strat.on_start()

        buy = Signal(
            timestamp=_BASE,
            symbol=_SYMBOL,
            direction="long",
            quantity=300,
            reason="buy",
        )
        sell = Signal(
            timestamp=_BASE,
            symbol=_SYMBOL,
            direction="long",
            quantity=-100,
            reason="sell",
        )
        result = strat._merge_signals([buy], [sell])
        assert len(result) == 0

    def test_merge_one_empty(self) -> None:
        """只有一边有信号时直接采用。"""
        from qs.commons.signal import Signal

        strat = CombinedStrategy()
        strat.on_start()

        s = Signal(
            timestamp=_BASE,
            symbol=_SYMBOL,
            direction="long",
            quantity=300,
            reason="only",
        )
        assert strat._merge_signals([s], []) == [s]
        assert strat._merge_signals([], [s]) == [s]
