"""T3.1.3: PortfolioView 单元测试。"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.trade import Trade
from qs.portfolio.view import PortfolioView

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("510300")


def _buy_trade(quantity: int = 100, price: float = 10.0) -> Trade:
    return Trade(
        order_id=1,
        timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
        symbol=_SYMBOL,
        side="buy",
        price=price,
        quantity=quantity,
        commission=3.0,
        stamp_duty=0.0,
    )


class TestPortfolioViewCash:
    def test_cash_reflects_portfolio(self) -> None:
        """TS-1: cash 反映 Portfolio 当前现金。"""
        pf = Portfolio.create(initial_cash=100000.0)
        view = PortfolioView(pf)
        assert view.cash == 100000.0

    def test_cash_after_trade(self) -> None:
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy_trade(100, 10.0))
        view = PortfolioView(pf)
        # cash = 100000 - 1000 - 3 = 98997
        assert abs(view.cash - 98997.0) < 0.01


class TestPortfolioViewPosition:
    def test_empty_position(self) -> None:
        """TS-2: 空仓时 position_quantity=0, position_avg_cost=0.0。"""
        pf = Portfolio.create(initial_cash=100000.0)
        view = PortfolioView(pf)
        assert view.position_quantity == 0
        assert view.position_avg_cost == 0.0

    def test_after_buy(self) -> None:
        """TS-3: 买入后 position_quantity / position_avg_cost 正确。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy_trade(100, 10.0))
        view = PortfolioView(pf)
        assert view.position_quantity == 100
        assert view.position_avg_cost > 0


class TestPortfolioViewEquity:
    def test_total_equity(self) -> None:
        """TS-4: total_equity 与 Portfolio.current_equity 一致。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy_trade(100, 10.0))
        view = PortfolioView(pf)
        assert view.total_equity == pf.current_equity

    def test_drawdown(self) -> None:
        """TS-5: drawdown 与 Portfolio.drawdown 一致。"""
        pf = Portfolio.create(initial_cash=100000.0)
        view = PortfolioView(pf)
        assert view.drawdown == pf.drawdown


class TestPortfolioViewLiveUpdate:
    def test_view_follows_portfolio(self) -> None:
        """TS-6: 视图跟随 Portfolio 实时更新。"""
        pf = Portfolio.create(initial_cash=100000.0)
        view = PortfolioView(pf)

        # 初始状态
        assert view.position_quantity == 0

        # 买入后不重建视图，直接更新
        pf.apply_trade(_buy_trade(100, 10.0))
        assert view.position_quantity == 100

        # 更新市价
        pf.update_market_price(_SYMBOL, 11.0)
        assert abs(view.market_value - 1100.0) < 0.01
