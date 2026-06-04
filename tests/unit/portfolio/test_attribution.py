"""PerformanceAttribution 单元测试。"""

from datetime import datetime
from zoneinfo import ZoneInfo

from qs.commons.types import Symbol
from qs.portfolio.attribution import PerformanceAttribution
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.trade import Trade

_TZ = ZoneInfo("Asia/Shanghai")
_SYM_A = Symbol("600519")
_SYM_B = Symbol("000858")


def _buy(sym: Symbol, price: float, qty: int, oid: int = 1) -> Trade:
    return Trade(
        order_id=oid,
        timestamp=datetime(2024, 1, 2, tzinfo=_TZ),
        symbol=sym,
        side="buy",
        price=price,
        quantity=qty,
        commission=price * qty * 0.0003,
        stamp_duty=0.0,
    )


def _sell(sym: Symbol, price: float, qty: int, oid: int = 2) -> Trade:
    return Trade(
        order_id=oid,
        timestamp=datetime(2024, 1, 3, tzinfo=_TZ),
        symbol=sym,
        side="sell",
        price=price,
        quantity=qty,
        commission=price * qty * 0.0003,
        stamp_duty=price * qty * 0.001,
    )


class TestSingleSymbol:
    def test_realized_profit(self) -> None:
        """已实现盈利。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy(_SYM_A, 10.0, 100, oid=1))
        pf.apply_trade(_sell(_SYM_A, 12.0, 100, oid=2))

        attr = PerformanceAttribution(pf)
        report = attr.by_symbol[_SYM_A]
        assert report.realized_pnl > 0
        assert report.num_trades == 2
        assert report.num_winning == 1

    def test_realized_loss(self) -> None:
        """已实现亏损。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy(_SYM_A, 10.0, 100, oid=1))
        pf.apply_trade(_sell(_SYM_A, 8.0, 100, oid=2))

        attr = PerformanceAttribution(pf)
        report = attr.by_symbol[_SYM_A]
        assert report.realized_pnl < 0
        assert report.num_losing == 1

    def test_unrealized_pnl(self) -> None:
        """未实现盈亏。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy(_SYM_A, 10.0, 100, oid=1))
        pf.update_market_price(_SYM_A, 12.0)

        attr = PerformanceAttribution(pf)
        report = attr.by_symbol[_SYM_A]
        assert report.unrealized_pnl > 0  # (12-10)*100 = 200
        assert report.total_pnl > 0

    def test_return_contribution(self) -> None:
        """收益率贡献。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy(_SYM_A, 10.0, 100, oid=1))
        pf.apply_trade(_sell(_SYM_A, 12.0, 100, oid=2))

        attr = PerformanceAttribution(pf)
        report = attr.by_symbol[_SYM_A]
        assert report.return_contribution > 0  # 正收益


class TestMultiSymbol:
    def test_two_symbols(self) -> None:
        """两个品种分别归因。"""
        pf = Portfolio.create(initial_cash=100000.0)
        # A 赚钱
        pf.apply_trade(_buy(_SYM_A, 10.0, 100, oid=1))
        pf.apply_trade(_sell(_SYM_A, 12.0, 100, oid=2))
        # B 亏钱
        pf.apply_trade(_buy(_SYM_B, 50.0, 100, oid=3))
        pf.apply_trade(_sell(_SYM_B, 48.0, 100, oid=4))

        attr = PerformanceAttribution(pf)
        assert len(attr.by_symbol) == 2
        assert attr.by_symbol[_SYM_A].realized_pnl > 0
        assert attr.by_symbol[_SYM_B].realized_pnl < 0

    def test_top_and_worst_performer(self) -> None:
        """最好和最差品种。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy(_SYM_A, 10.0, 100, oid=1))
        pf.apply_trade(_sell(_SYM_A, 12.0, 100, oid=2))
        pf.apply_trade(_buy(_SYM_B, 50.0, 100, oid=3))
        pf.apply_trade(_sell(_SYM_B, 48.0, 100, oid=4))

        attr = PerformanceAttribution(pf)
        assert attr.top_performer is not None
        assert attr.top_performer.symbol == _SYM_A
        assert attr.worst_performer is not None
        assert attr.worst_performer.symbol == _SYM_B

    def test_weight_contribution(self) -> None:
        """风险权重贡献。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy(_SYM_A, 10.0, 100, oid=1))
        pf.apply_trade(_buy(_SYM_B, 50.0, 100, oid=2))

        attr = PerformanceAttribution(pf)
        # 权重之和应接近 1.0
        total_weight = sum(a.weight_contribution for a in attr.by_symbol.values())
        assert abs(total_weight - 1.0) < 0.01


class TestEdgeCases:
    def test_no_trades(self) -> None:
        """无交易。"""
        pf = Portfolio.create(initial_cash=100000.0)
        attr = PerformanceAttribution(pf)
        assert len(attr.by_symbol) == 0
        assert attr.top_performer is None

    def test_summary(self) -> None:
        """文本摘要。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy(_SYM_A, 10.0, 100, oid=1))
        pf.apply_trade(_sell(_SYM_A, 12.0, 100, oid=2))

        attr = PerformanceAttribution(pf)
        text = attr.summary()
        assert "600519" in text
        assert "PnL" in text
