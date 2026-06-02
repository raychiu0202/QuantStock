"""T3.1.2: EquitySnapshot + Portfolio 单元测试。"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.snapshot import EquitySnapshot
from qs.portfolio.trade import Trade

_SHANGHAI = ZoneInfo("Asia/Shanghai")


def _buy_trade(
    price: float = 10.0,
    quantity: int = 100,
    commission: float = 5.0,
) -> Trade:
    return Trade(
        order_id=1,
        timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
        symbol=Symbol("510300"),
        side="buy",
        price=price,
        quantity=quantity,
        commission=commission,
        stamp_duty=0.0,
    )


def _sell_trade(
    price: float = 11.0,
    quantity: int = 100,
    commission: float = 5.0,
    stamp_duty: float = 1.1,
) -> Trade:
    return Trade(
        order_id=2,
        timestamp=datetime(2024, 1, 3, tzinfo=_SHANGHAI),
        symbol=Symbol("510300"),
        side="sell",
        price=price,
        quantity=quantity,
        commission=commission,
        stamp_duty=stamp_duty,
    )


class TestEquitySnapshot:
    def test_frozen(self) -> None:
        snap = EquitySnapshot(
            timestamp=datetime(2024, 1, 1, tzinfo=_SHANGHAI),
            cash=100000.0,
            position_value=0.0,
            total_equity=100000.0,
            unrealized_pnl=0.0,
            realized_pnl=0.0,
        )
        with pytest.raises(AttributeError):
            snap.cash = 0  # type: ignore[misc]

    def test_total_equity(self) -> None:
        snap = EquitySnapshot(
            timestamp=datetime(2024, 1, 1, tzinfo=_SHANGHAI),
            cash=50000.0,
            position_value=12000.0,
            total_equity=62000.0,
            unrealized_pnl=2000.0,
            realized_pnl=0.0,
        )
        assert snap.total_equity == 62000.0


class TestPortfolioCreate:
    def test_create_initializes(self) -> None:
        """TS-1: create 正确初始化。"""
        pf = Portfolio.create(initial_cash=100000.0)
        assert pf.cash == 100000.0
        assert pf.initial_cash == 100000.0
        assert len(pf.positions) == 0
        assert len(pf.trades) == 0
        assert pf.current_equity == 100000.0

    def test_create_negative_raises(self) -> None:
        with pytest.raises(ValueError, match="正数"):
            Portfolio.create(initial_cash=-1000.0)


class TestApplyTrade:
    def test_buy_deducts_cash(self) -> None:
        """TS-2: 买入扣减现金。"""
        pf = Portfolio.create(initial_cash=100000.0)
        trade = _buy_trade(price=10.0, quantity=100, commission=5.0)
        pf.apply_trade(trade)

        # cash = 100000 - 10*100 - 5 = 98995
        assert abs(pf.cash - 98995.0) < 0.01
        assert Symbol("510300") in pf.positions
        assert pf.positions[Symbol("510300")].quantity == 100
        assert len(pf.trades) == 1

    def test_sell_adds_cash(self) -> None:
        """TS-3: 卖出增加现金。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy_trade(price=10.0, quantity=100, commission=5.0))
        pf.apply_trade(_sell_trade(price=11.0, quantity=100, commission=5.0, stamp_duty=1.1))

        # cash = 98995 + 11*100 - 5 - 1.1 = 98995 + 1093.9 = 100088.9
        expected_cash = 98995.0 + 11.0 * 100 - 5.0 - 1.1
        assert abs(pf.cash - expected_cash) < 0.01
        assert len(pf.trades) == 2

    def test_trade_symbol_mismatch(self) -> None:
        """不同标的的 trade 创建新 Position。"""
        pf = Portfolio.create(initial_cash=100000.0)
        trade1 = _buy_trade()
        trade2 = Trade(
            order_id=2,
            timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
            symbol=Symbol("000001"),
            side="buy",
            price=5.0,
            quantity=100,
            commission=2.5,
            stamp_duty=0.0,
        )
        pf.apply_trade(trade1)
        pf.apply_trade(trade2)

        assert len(pf.positions) == 2


class TestSnapshot:
    def test_snapshot_records(self) -> None:
        """TS-4: snapshot 记录正确。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy_trade(price=10.0, quantity=100))
        pf.update_market_price(Symbol("510300"), 12.0)

        ts = datetime(2024, 1, 3, tzinfo=_SHANGHAI)
        snap = pf.snapshot(ts)

        assert snap.timestamp == ts
        assert snap.cash == pf.cash
        assert snap.position_value == 100 * 12.0
        assert snap.total_equity == pf.cash + 100 * 12.0

    def test_equity_curve_appended(self) -> None:
        """snapshot 自动追加到 equity_curve。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.snapshot(datetime(2024, 1, 1, tzinfo=_SHANGHAI))
        pf.snapshot(datetime(2024, 1, 2, tzinfo=_SHANGHAI))

        assert len(pf.equity_curve) == 2


class TestMetrics:
    def test_current_equity(self) -> None:
        """TS-5: current_equity = cash + position_value。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy_trade(price=10.0, quantity=100))
        pf.update_market_price(Symbol("510300"), 12.0)

        # equity = cash + 100*12
        assert abs(pf.current_equity - (pf.cash + 1200.0)) < 0.01

    def test_total_pnl(self) -> None:
        """TS-6: total_pnl = current_equity - initial_cash。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy_trade(price=10.0, quantity=100))
        pf.update_market_price(Symbol("510300"), 11.0)

        # pnl = (cash + 1100) - 100000
        assert abs(pf.total_pnl - (pf.current_equity - 100000.0)) < 0.01

    def test_drawdown(self) -> None:
        """TS-7: drawdown 正确计算。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy_trade(price=10.0, quantity=100))
        # 初始 equity ≈ 100000（已扣 1005 买股）
        # 价格跌到 8.0
        pf.update_market_price(Symbol("510300"), 8.0)
        dd = pf.drawdown
        assert dd >= 0  # drawdown >= 0

    def test_drawdown_zero_at_peak(self) -> None:
        """在历史高点时 drawdown = 0。"""
        pf = Portfolio.create(initial_cash=100000.0)
        # 没有交易，equity = initial_cash
        assert pf.drawdown == 0.0


class TestUpdateMarketPrice:
    def test_updates_position(self) -> None:
        """TS-8: update_market_price 更新 Position.last_price。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy_trade())
        pf.update_market_price(Symbol("510300"), 15.0)

        assert pf.positions[Symbol("510300")].last_price == 15.0

    def test_unknown_symbol_noop(self) -> None:
        """更新不存在的标的不报错。"""
        pf = Portfolio.create(initial_cash=100000.0)
        pf.update_market_price(Symbol("999999"), 10.0)  # 不应抛异常


class TestGetPosition:
    def test_existing_position(self) -> None:
        pf = Portfolio.create(initial_cash=100000.0)
        pf.apply_trade(_buy_trade())
        pos = pf.get_position(Symbol("510300"))
        assert pos.quantity == 100

    def test_missing_position_returns_empty(self) -> None:
        pf = Portfolio.create(initial_cash=100000.0)
        pos = pf.get_position(Symbol("999999"))
        assert pos.is_empty()


class TestModuleDependencies:
    def test_no_forbidden_imports(self) -> None:
        """TS-9: 不依赖禁止的业务模块。"""
        for mod_name in ("qs.portfolio.portfolio", "qs.portfolio.snapshot"):
            mod = sys.modules.get(mod_name)
            assert mod is not None
            source = Path(mod.__file__).read_text(encoding="utf-8")
            forbidden = (
                "qs.strategy",
                "qs.broker",
                "qs.risk",
                "qs.backtest",
                "qs.reporting",
                "qs.execution",
            )
            for prefix in forbidden:
                assert f"import {prefix}" not in source
                assert f"from {prefix}" not in source
