"""MomentumStrategy 单元测试。"""

from datetime import datetime, timedelta
from unittest.mock import MagicMock
from zoneinfo import ZoneInfo

from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.view import PortfolioView
from qs.strategy.builtin.momentum import MomentumStrategy
from qs.strategy.indicators.roc import ROC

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


def _feed(strat: MomentumStrategy, bar: MarketData, in_position: bool = False) -> list:
    strat._current_bar = bar
    if in_position:
        strat._portfolio_view = _make_view_with_position()
    else:
        strat._portfolio_view = _make_view()
    strat.on_bar(bar)
    return strat.drain_signals()


class TestROC:
    """ROC 指标测试。"""

    def test_not_ready_initially(self) -> None:
        roc = ROC(3)
        roc.update(10.0)
        assert not roc.is_ready
        assert roc.value is None

    def test_value_after_period(self) -> None:
        roc = ROC(3)
        roc.update(100.0)
        roc.update(105.0)
        roc.update(110.0)
        roc.update(115.0)  # 现在 window = [100, 105, 110, 115]
        assert roc.is_ready
        # ROC = (115 - 100) / 100 * 100 = 15.0
        assert roc.value == 15.0

    def test_negative_roc(self) -> None:
        roc = ROC(2)
        roc.update(110.0)
        roc.update(100.0)
        roc.update(90.0)  # window = [110, 100, 90]
        assert roc.is_ready
        # ROC = (90 - 110) / 110 * 100 = -18.18...
        assert roc.value is not None
        assert roc.value < 0


class TestMomentumStrategy:
    """MomentumStrategy 核心逻辑测试。"""

    def test_init(self) -> None:
        strat = MomentumStrategy()
        assert strat._roc is None
        assert strat._sma is None

    def test_on_start(self) -> None:
        strat = MomentumStrategy()
        strat.on_start()
        assert strat._roc is not None
        assert strat._sma is not None
        assert strat._atr is not None

    def test_no_signal_before_ready(self) -> None:
        """指标未就绪前不产生信号。"""
        strat = MomentumStrategy(roc_period=3, sma_period=5)
        strat.on_start()
        for p in [100.0] * 5:
            signals = _feed(strat, _bar(p))
            assert not signals

    def test_no_signal_when_below_sma(self) -> None:
        """价格低于 SMA 不买入。"""
        strat = MomentumStrategy(roc_period=3, sma_period=5, roc_threshold=5.0)
        strat.on_start()
        # 价格逐步下降 — SMA 在上方
        prices = [100, 99, 98, 97, 96, 95, 94, 93]
        for p in prices:
            signals = _feed(strat, _bar(p))
            assert not signals

    def test_buy_on_momentum(self) -> None:
        """ROC > 阈值 + 价格 > SMA → 买入。"""
        strat = MomentumStrategy(roc_period=3, sma_period=5, atr_period=5, roc_threshold=3.0)
        strat.on_start()
        # 先横盘建立 SMA 基准，然后大幅拉升触发 ROC
        prices = [100] * 10 + [105, 110, 120]
        all_signals = []
        for p in prices:
            all_signals.extend(_feed(strat, _bar(p)))
        assert len(all_signals) >= 1
        assert all_signals[0].quantity > 0

    def test_sell_on_momentum_loss(self) -> None:
        """ROC 转负 → 卖出。"""
        strat = MomentumStrategy(roc_period=3, sma_period=5, atr_period=5, roc_threshold=3.0)
        strat.on_start()

        # 先拉升买入
        prices = [100] * 10 + [105, 110, 120]
        for p in prices:
            _feed(strat, _bar(p))
        assert strat._in_position

        # 然后下跌让 ROC 转负
        sell_prices = [110, 100, 85]
        signals = []
        for p in sell_prices:
            strat._in_position = True
            signals.extend(_feed(strat, _bar(p), in_position=True))

        # 应该在某个点产生卖出信号
        sell_signals = [s for s in signals if s.quantity < 0]
        assert len(sell_signals) >= 1

    def test_sell_on_sma_break(self) -> None:
        """价格跌破 SMA → 卖出。"""
        strat = MomentumStrategy(roc_period=3, sma_period=5, atr_period=5, roc_threshold=3.0)
        strat.on_start()

        # 先拉升买入
        prices = [100] * 10 + [105, 110, 120]
        for p in prices:
            _feed(strat, _bar(p))
        assert strat._in_position

        # 然后跌破 SMA
        sell_signals = []
        for p in [100, 95, 85]:
            strat._in_position = True
            sell_signals.extend(_feed(strat, _bar(p), in_position=True))

        sells = [s for s in sell_signals if s.quantity < 0]
        assert len(sells) >= 1

    def test_parameter_validation(self) -> None:
        """参数校验。"""
        import pytest

        with pytest.raises(ValueError):
            MomentumStrategy(roc_period=0)
        with pytest.raises(ValueError):
            MomentumStrategy(sma_period=-1)
        with pytest.raises(ValueError):
            MomentumStrategy(roc_threshold=0)
        with pytest.raises(ValueError):
            MomentumStrategy(risk_per_trade_pct=0)
        with pytest.raises(ValueError):
            MomentumStrategy(trailing_stop_pct=2.0)
