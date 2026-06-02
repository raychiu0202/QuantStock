"""T3.1.1: Position + Trade 单元测试。"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from qs.commons.types import Symbol
from qs.portfolio.position import Position
from qs.portfolio.trade import Trade

_SHANGHAI = ZoneInfo("Asia/Shanghai")


def _buy_trade(
    symbol: str = "510300",
    price: float = 10.0,
    quantity: int = 100,
    commission: float = 5.0,
) -> Trade:
    return Trade(
        order_id=1,
        timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
        symbol=Symbol(symbol),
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


class TestTrade:
    def test_frozen(self) -> None:
        trade = _buy_trade()
        with pytest.raises(AttributeError):
            trade.price = 99.0  # type: ignore[misc]

    def test_fields(self) -> None:
        trade = _buy_trade(price=10.5, quantity=200)
        assert trade.side == "buy"
        assert trade.price == 10.5
        assert trade.quantity == 200


class TestPositionBuy:
    def test_single_buy(self) -> None:
        """TS-1: 买入后 quantity / average_cost 正确。"""
        pos = Position(symbol=Symbol("510300"))
        trade = _buy_trade(price=10.0, quantity=100, commission=5.0)
        pos.apply_trade(trade)

        assert pos.quantity == 100
        # avg_cost = (0 + 10.0 * 100 + 5.0) / 100 = 10.05
        assert abs(pos.average_cost - 10.05) < 0.001

    def test_multiple_buys(self) -> None:
        """TS-2: 多次买入 average_cost 加权平均。"""
        pos = Position(symbol=Symbol("510300"))
        pos.apply_trade(_buy_trade(price=10.0, quantity=100, commission=5.0))
        pos.apply_trade(_buy_trade(price=12.0, quantity=100, commission=6.0))

        assert pos.quantity == 200
        # avg = (100*10.05 + 100*12.006) / 200 = (1005 + 1200.6) / 200 ≈ 11.028
        # Actually: avg = (old_mv + new_amount + new_commission) / new_qty
        # 1st: qty=100, avg=10.05, mv=1005
        # 2nd: new_qty=200, avg = (1005 + 1200 + 6) / 200 = 2211/200 = 11.055
        assert abs(pos.average_cost - 11.055) < 0.001


class TestPositionSell:
    def test_sell_realized_pnl(self) -> None:
        """TS-3: 卖出后 realized_pnl 正确。"""
        pos = Position(symbol=Symbol("510300"))
        pos.apply_trade(_buy_trade(price=10.0, quantity=100, commission=5.0))
        pos.apply_trade(_sell_trade(price=11.0, quantity=100, commission=5.0, stamp_duty=1.1))

        # realized = (11.0 - 10.05) * 100 - 5.0 - 1.1 = 95 - 6.1 = 88.9
        expected_pnl = (11.0 - 10.05) * 100 - 5.0 - 1.1
        assert abs(pos.realized_pnl - expected_pnl) < 0.01

    def test_sell_updates_quantity(self) -> None:
        """TS-4: 卖出后 quantity 正确，average_cost 不变。"""
        pos = Position(symbol=Symbol("510300"))
        # buy 200 @ 10.0, commission=5.0 → avg = (2000+5)/200 = 10.025
        pos.apply_trade(_buy_trade(price=10.0, quantity=200, commission=5.0))
        pos.apply_trade(_sell_trade(price=11.0, quantity=100))

        assert pos.quantity == 100
        assert abs(pos.average_cost - 10.025) < 0.001

    def test_sell_all_clears_cost(self) -> None:
        """TS-5: 清仓后 average_cost 清零。"""
        pos = Position(symbol=Symbol("510300"))
        pos.apply_trade(_buy_trade(price=10.0, quantity=100))
        pos.apply_trade(_sell_trade(price=11.0, quantity=100))

        assert pos.quantity == 0
        assert pos.average_cost == 0.0


class TestValidation:
    def test_non_hundred_raises(self) -> None:
        """TS-6: 非整数倍抛 ValueError（R1）。"""
        pos = Position(symbol=Symbol("510300"))
        trade = _buy_trade(quantity=150)  # 不是 100 的整数倍
        with pytest.raises(ValueError, match="100"):
            pos.apply_trade(trade)

    def test_short_selling_raises(self) -> None:
        """TS-7: 做空抛 ValueError（R6）。"""
        pos = Position(symbol=Symbol("510300"))
        pos.apply_trade(_buy_trade(quantity=100))
        # 尝试卖出 200（持有 100）
        trade = _sell_trade(quantity=200)
        with pytest.raises(ValueError, match="做空|持仓|不足"):
            pos.apply_trade(trade)


class TestMarketPrice:
    def test_update_market_price(self) -> None:
        """TS-8: update_market_price 正确更新。"""
        pos = Position(symbol=Symbol("510300"))
        pos.apply_trade(_buy_trade(price=10.0, quantity=100))
        pos.update_market_price(11.0)

        assert pos.last_price == 11.0

    def test_market_value(self) -> None:
        """TS-9: market_value 正确。"""
        pos = Position(symbol=Symbol("510300"))
        pos.apply_trade(_buy_trade(price=10.0, quantity=100))
        pos.update_market_price(12.0)

        assert abs(pos.market_value - 1200.0) < 0.01

    def test_unrealized_pnl(self) -> None:
        """TS-9: unrealized_pnl 正确。"""
        pos = Position(symbol=Symbol("510300"))
        # buy 100 @ 10.0, commission=5.0 → avg=10.05
        pos.apply_trade(_buy_trade(price=10.0, quantity=100, commission=5.0))
        pos.update_market_price(12.0)

        # unrealized = (12.0 - 10.05) * 100 = 195.0
        assert abs(pos.unrealized_pnl - 195.0) < 0.01

    def test_empty_market_value(self) -> None:
        """空仓 market_value = 0。"""
        pos = Position(symbol=Symbol("510300"))
        assert pos.market_value == 0.0


class TestIsEmpty:
    def test_is_empty_new(self) -> None:
        """TS-10: 新建 Position is_empty。"""
        pos = Position(symbol=Symbol("510300"))
        assert pos.is_empty()

    def test_not_empty_after_buy(self) -> None:
        pos = Position(symbol=Symbol("510300"))
        pos.apply_trade(_buy_trade())
        assert not pos.is_empty()

    def test_empty_after_sell_all(self) -> None:
        pos = Position(symbol=Symbol("510300"))
        pos.apply_trade(_buy_trade())
        pos.apply_trade(_sell_trade())
        assert pos.is_empty()


class TestModuleDependencies:
    def test_no_forbidden_imports(self) -> None:
        """TS-11: 不依赖禁止的业务模块。"""
        for mod_name in ("qs.portfolio.position", "qs.portfolio.trade"):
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
