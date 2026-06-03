"""BollingerRevertStrategy 单元测试。"""

from datetime import datetime
from unittest.mock import MagicMock
from zoneinfo import ZoneInfo

import pytest

from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.view import PortfolioView
from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("600000")


def _bar(
    close: float,
    day: int = 1,
    vol: float = 1000.0,
    high: float | None = None,
    low: float | None = None,
) -> MarketData:
    return MarketData(
        timestamp=datetime(2024, 1, day, tzinfo=_SHANGHAI),
        symbol=_SYMBOL,
        timeframe=Timeframe.DAY,
        open=close,
        high=high if high is not None else close * 1.01,
        low=low if low is not None else close * 0.99,
        close=close,
        volume=vol,
    )


def _make_view(equity: float = 100000.0) -> PortfolioView:
    return PortfolioView(Portfolio.create(initial_cash=equity))


def _make_view_with_position(equity: float = 100000.0, qty: int = 100) -> MagicMock:
    """Mock PortfolioView with position for sell() to work."""
    view = MagicMock(spec=PortfolioView)
    view.total_equity = equity
    view.cash = equity
    view.position_quantity = qty
    return view


def _feed(
    strat: BollingerRevertStrategy,
    bar: MarketData,
    in_position: bool = False,
) -> list:
    """模拟引擎行为：设置 _current_bar + _portfolio_view 后调用 on_bar。"""
    strat._current_bar = bar
    if in_position:
        strat._portfolio_view = _make_view_with_position()
    else:
        strat._portfolio_view = _make_view()
    strat.on_bar(bar)
    return strat.drain_signals()


class TestBollingerRevertStrategy:
    """BollingerRevertStrategy 核心逻辑测试。"""

    def test_init_default_params(self) -> None:
        strat = BollingerRevertStrategy()
        assert strat._bb_period == 20
        assert strat._rsi_oversold == 30.0

    def test_init_invalid_params(self) -> None:
        with pytest.raises(ValueError, match="bb_period"):
            BollingerRevertStrategy(bb_period=0)

        with pytest.raises(ValueError, match="rsi_oversold"):
            BollingerRevertStrategy(rsi_oversold=60.0)

    def test_no_signal_before_ready(self) -> None:
        strat = BollingerRevertStrategy(bb_period=5, rsi_period=5, atr_period=5)
        strat.on_start()
        signals = _feed(strat, _bar(10.0, day=1))
        assert not signals

    def test_buy_on_oversold_below_lower(self) -> None:
        """RSI < threshold + close < 下轨 → 买入。"""
        strat = BollingerRevertStrategy(
            bb_period=5,
            rsi_period=5,
            atr_period=5,
            rsi_oversold=40.0,
        )
        strat.on_start()

        # 先涨后跌：RSI 会因下跌而降低
        day = 1
        prices_up = [100.0] * 5 + [105.0] * 5
        for p in prices_up:
            _feed(strat, _bar(p, day=day))
            day += 1

        # 下跌阶段触发 RSI 超卖
        prices_down = [100.0, 95.0, 90.0, 85.0, 80.0]
        signals = []
        for p in prices_down:
            signals.extend(_feed(strat, _bar(p, day=day)))
            day += 1

        assert len(signals) > 0
        assert signals[0].quantity > 0

    def test_sell_on_return_to_middle(self) -> None:
        """持仓中价格回归中轨 → 卖出。"""
        strat = BollingerRevertStrategy(
            bb_period=5,
            rsi_period=5,
            atr_period=5,
            rsi_oversold=40.0,
            trailing_stop_pct=0.10,
        )
        strat.on_start()

        # 喂稳定价格让 BB 就绪
        day = 1
        for _ in range(6):
            _feed(strat, _bar(95.0, day=day))
            day += 1

        # 模拟持仓
        strat._in_position = True
        strat._entry_price = 90.0
        strat._highest_since_entry = 95.0

        # 喂中轨附近价格，触发回归中轨卖出
        for _ in range(3):
            signals = _feed(strat, _bar(95.0, day=day), in_position=True)
            day += 1
            if signals:
                assert signals[0].quantity < 0
                assert "中轨" in signals[0].reason
                return
            # 恢复持仓
            strat._in_position = True
            strat._entry_price = 90.0
            strat._highest_since_entry = 95.0

        pytest.fail("未触发回归中轨卖出")

    def test_trailing_stop(self) -> None:
        """盈利中价格回落触发移动止损。"""
        strat = BollingerRevertStrategy(
            bb_period=5,
            rsi_period=5,
            atr_period=5,
            trailing_stop_pct=0.05,
        )
        strat.on_start()

        # 喂稳定价格让指标就绪
        day = 1
        for _ in range(6):
            _feed(strat, _bar(95.0, day=day))
            day += 1

        # 模拟持仓：买入价 90，最高涨到 100
        strat._in_position = True
        strat._entry_price = 90.0
        strat._highest_since_entry = 100.0

        # close = 94 < trailing_line = 100×(1-0.05) = 95 且 > entry = 90
        signals = _feed(strat, _bar(94.0, day=day, high=100.0, low=93.0), in_position=True)
        assert len(signals) == 1
        assert signals[0].quantity < 0
        assert "移动止损" in signals[0].reason

    def test_fixed_stop_loss(self) -> None:
        """亏损时触发固定止损。"""
        strat = BollingerRevertStrategy(
            bb_period=5,
            rsi_period=5,
            atr_period=5,
            trailing_stop_pct=0.05,
        )
        strat.on_start()

        # 喂稳定价格让指标就绪
        day = 1
        for _ in range(6):
            _feed(strat, _bar(100.0, day=day))
            day += 1

        # 模拟持仓：买入价 100
        strat._in_position = True
        strat._entry_price = 100.0
        strat._highest_since_entry = 100.0

        # close = 84 < 100 × (1 - 0.15) = 85 → 固定止损
        signals = _feed(strat, _bar(84.0, day=day, high=100.0, low=83.0), in_position=True)
        assert len(signals) == 1
        assert signals[0].quantity < 0
        assert "止损" in signals[0].reason
