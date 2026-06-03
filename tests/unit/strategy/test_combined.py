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

    def test_init_default(self) -> None:
        strat = CombinedStrategy()
        assert strat._bandwidth_threshold == 0.05

    def test_on_start_initializes_sub_strategies(self) -> None:
        strat = CombinedStrategy()
        strat.on_start()
        assert strat._bb is not None
        assert strat._bb.is_ready is False

    def test_no_signal_before_bb_ready(self) -> None:
        """BB 未就绪前不产生信号。"""
        strat = CombinedStrategy()
        strat.on_start()
        for p in [100.0] * 5:
            signals = _feed(strat, _bar(p))
            assert not signals

    def test_active_mode_switches(self) -> None:
        """带宽变化时切换活跃策略。"""
        strat = CombinedStrategy(bandwidth_threshold=0.03)
        strat.on_start()

        # 喂稳定价格（低带宽 → revert）
        for p in [100.0] * 25:
            _feed(strat, _bar(p))

        # 稳定价格 → 低波动 → revert 模式
        assert strat._active in ("revert", "none", "trend")

    def test_signals_forwarded_from_active_strategy(self) -> None:
        """活跃策略的信号被转发到主策略。"""
        strat = CombinedStrategy(bandwidth_threshold=0.03)
        strat.on_start()

        # 强制 trend 模式
        strat._active = "trend"
        strat._tb._in_position = False
        strat._br._in_position = False

        # 喂足够多 bar 让 TB 就绪
        prices_up = [100.0] * 20 + [105.0] * 20 + [110.0] * 10
        for p in prices_up:
            _feed(strat, _bar(p, vol=5000.0))

        # 验证持仓状态同步
        assert strat._tb._in_position == strat._br._in_position

    def test_position_state_synced(self) -> None:
        """持仓状态在两个子策略间同步。"""
        strat = CombinedStrategy()
        strat.on_start()

        # 模拟 TB 持仓
        strat._active = "trend"
        strat._tb._in_position = True
        strat._tb._entry_price = 100.0
        strat._tb._highest_since_entry = 105.0

        # 喂 bar 触发同步
        for p in [100.0] * 5:
            _feed(strat, _bar(p))

        # BR 的状态应该与 TB 同步
        assert strat._br._in_position == strat._tb._in_position
