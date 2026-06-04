"""PortfolioRiskManager 单元测试。"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from qs.commons.signal import Signal
from qs.commons.types import Symbol
from qs.market.sector import SectorClassifier
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.trade import Trade
from qs.risk.base import RiskManager
from qs.risk.basic import BasicRiskManager, RiskRules
from qs.risk.portfolio_risk import PortfolioRiskManager, PortfolioRiskRules

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYM_A = Symbol("600519")
_SYM_B = Symbol("000858")


def _buy_signal(quantity: int = 100, symbol: Symbol = _SYM_A) -> Signal:
    return Signal(
        timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
        symbol=symbol,
        direction="long",
        quantity=quantity,
        reason="test buy",
    )


def _sell_signal(quantity: int = 100, symbol: Symbol = _SYM_A) -> Signal:
    return Signal(
        timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
        symbol=symbol,
        direction="long",
        quantity=-quantity,
        reason="test sell",
    )


def _apply_buy(
    pf: Portfolio,
    symbol: Symbol,
    price: float,
    quantity: int,
    order_id: int = 1,
) -> None:
    """辅助：给 portfolio 加一笔买入。"""
    pf.apply_trade(
        Trade(
            order_id=order_id,
            timestamp=datetime(2024, 1, 1, tzinfo=_SHANGHAI),
            symbol=symbol,
            side="buy",
            price=price,
            quantity=quantity,
            commission=price * quantity * 0.0003,
            stamp_duty=0.0,
        )
    )


class TestPortfolioRiskManagerInheritance:
    def test_is_risk_manager(self) -> None:
        """PortfolioRiskManager 是 RiskManager 子类。"""
        rm = PortfolioRiskManager(PortfolioRiskRules())
        assert isinstance(rm, RiskManager)
        assert isinstance(rm, BasicRiskManager)


class TestTotalExposure:
    def test_buy_passes_within_limit(self) -> None:
        """总仓位在限额内通过。"""
        pf = Portfolio.create(initial_cash=100000.0)
        rules = PortfolioRiskRules(max_total_exposure=0.5)
        rm = PortfolioRiskManager(rules)
        # 0.5 * 100000 = 50000, price=10 → max 5000 股
        order = rm.check(_buy_signal(100), pf, price=10.0)
        assert order is not None
        assert order.quantity == 100

    def test_buy_reduces_quantity_near_limit(self) -> None:
        """接近总仓位上限时自动缩减数量。"""
        pf = Portfolio.create(initial_cash=100000.0)
        # 已买 4000 股 @ 10 = 40000，接近 50000 上限
        _apply_buy(pf, _SYM_A, 10.0, 4000)
        pf.update_market_price(_SYM_A, 10.0)

        rules = PortfolioRiskRules(max_total_exposure=0.5)
        rm = PortfolioRiskManager(rules)
        # 剩余额度 ≈ 50000 - 40000 = 10000 → 最多再买 1000 股
        order = rm.check(_buy_signal(5000), pf, price=10.0)
        assert order is not None
        assert order.quantity <= 1000

    def test_buy_rejected_at_limit(self) -> None:
        """已达总仓位上限拒绝买入。"""
        pf = Portfolio.create(initial_cash=100000.0)
        # 买入 5000 股 @ 10 = 50000，达到 50% 上限
        _apply_buy(pf, _SYM_A, 10.0, 5000)
        pf.update_market_price(_SYM_A, 10.0)

        rules = PortfolioRiskRules(max_total_exposure=0.5)
        rm = PortfolioRiskManager(rules)
        order = rm.check(_buy_signal(100), pf, price=10.0)
        assert order is None


class TestSymbolWeight:
    def test_buy_passes_within_weight(self) -> None:
        """单品种权重在限额内通过。"""
        pf = Portfolio.create(initial_cash=100000.0)
        rules = PortfolioRiskRules(max_symbol_weight=0.3)
        rm = PortfolioRiskManager(rules)
        # 0.3 * 100000 = 30000, price=10 → max 3000 股
        order = rm.check(_buy_signal(100), pf, price=10.0)
        assert order is not None

    def test_buy_reduces_near_weight_limit(self) -> None:
        """接近单品种权重上限时自动缩减。"""
        pf = Portfolio.create(initial_cash=100000.0)
        # 已买 2500 股 @ 10 = 25000，权重上限 30%
        _apply_buy(pf, _SYM_A, 10.0, 2500)
        pf.update_market_price(_SYM_A, 10.0)

        rules = PortfolioRiskRules(max_symbol_weight=0.3)
        rm = PortfolioRiskManager(rules)
        # 剩余额度 ≈ 30000 - 25000 = 5000 → 最多再买 500 股
        order = rm.check(_buy_signal(2000), pf, price=10.0)
        assert order is not None
        assert order.quantity <= 500

    def test_different_symbols_independent(self) -> None:
        """不同品种权重独立计算。"""
        pf = Portfolio.create(initial_cash=100000.0)
        # A 品种满仓（30%），B 品种不受影响
        _apply_buy(pf, _SYM_A, 10.0, 3000, order_id=1)
        pf.update_market_price(_SYM_A, 10.0)

        rules = PortfolioRiskRules(max_symbol_weight=0.3)
        rm = PortfolioRiskManager(rules)

        # A 已满，再买 A 被拒
        order_a = rm.check(_buy_signal(100, _SYM_A), pf, price=10.0)
        assert order_a is None

        # B 未买，正常通过
        order_b = rm.check(_buy_signal(100, _SYM_B), pf, price=10.0)
        assert order_b is not None


class TestCombinedRules:
    def test_total_and_symbol_both_apply(self) -> None:
        """总仓位和单品种权重同时生效。"""
        pf = Portfolio.create(initial_cash=100000.0)
        # A 品种已买 2000 @ 10 = 20000（20% 权重）
        _apply_buy(pf, _SYM_A, 10.0, 2000, order_id=1)
        pf.update_market_price(_SYM_A, 10.0)

        rules = PortfolioRiskRules(
            max_total_exposure=0.4,  # 总上限 40000
            max_symbol_weight=0.25,  # 单品种上限 25000
        )
        rm = PortfolioRiskManager(rules)

        # A 再买：权重剩 5000（25000 - 20000），总额度剩 20000（40000 - 20000）
        # 取较小值 = 5000 → 500 股
        order = rm.check(_buy_signal(5000, _SYM_A), pf, price=10.0)
        assert order is not None
        assert order.quantity <= 500

    def test_sell_always_passes(self) -> None:
        """卖出不受总仓位/单品种权重限制。"""
        pf = Portfolio.create(initial_cash=100000.0)
        _apply_buy(pf, _SYM_A, 10.0, 200)

        rules = PortfolioRiskRules(max_total_exposure=0.1, max_symbol_weight=0.05)
        rm = PortfolioRiskManager(rules)
        order = rm.check(_sell_signal(100), pf, price=10.0)
        assert order is not None
        assert order.side == "sell"


class TestDefaultRules:
    def test_defaults_allow_normal_trading(self) -> None:
        """默认规则不限制正常交易。"""
        pf = Portfolio.create(initial_cash=100000.0)
        rm = PortfolioRiskManager(PortfolioRiskRules())
        order = rm.check(_buy_signal(100), pf, price=10.0)
        assert order is not None
        assert order.quantity == 100

    def test_should_stop_inherited(self) -> None:
        """继承 BasicRiskManager 的最大回撤止损。"""
        pf = Portfolio.create(initial_cash=100000.0)
        rules = PortfolioRiskRules(base_rules=RiskRules(max_drawdown=0.20))
        rm = PortfolioRiskManager(rules)
        assert not rm.should_stop(pf)


class TestSectorLimit:
    """R8: 行业集中度限制。"""

    _SYM_PINGAN = Symbol("601318")  # 非银金融

    def test_no_classifier_skips_sector_check(self) -> None:
        """无 SectorClassifier 时跳过行业检查。"""
        pf = Portfolio.create(initial_cash=100000.0)
        rules = PortfolioRiskRules(max_sector_weight=0.2)
        rm = PortfolioRiskManager(rules)
        # 无 classifier → 不限制
        order = rm.check(_buy_signal(100), pf, price=10.0)
        assert order is not None

    def test_sector_within_limit_passes(self) -> None:
        """行业占比在限额内通过。"""
        pf = Portfolio.create(initial_cash=100000.0)
        classifier = SectorClassifier()
        rules = PortfolioRiskRules(max_sector_weight=0.3)
        rm = PortfolioRiskManager(rules, sector_classifier=classifier)
        # 茅台（食品饮料）占比仅 1%，远低于 30%
        order = rm.check(_buy_signal(100), pf, price=10.0)
        assert order is not None

    def test_sector_at_limit_reduces_quantity(self) -> None:
        """行业接近上限时自动缩减。"""
        pf = Portfolio.create(initial_cash=100000.0)
        # 已买茅台 2000 股 @ 10 = 20000（食品饮料，占 20%）
        _apply_buy(pf, _SYM_A, 10.0, 2000, order_id=1)
        pf.update_market_price(_SYM_A, 10.0)

        classifier = SectorClassifier()
        rules = PortfolioRiskRules(max_sector_weight=0.25)  # 行业上限 25%
        rm = PortfolioRiskManager(rules, sector_classifier=classifier)

        # 买五粮液（同属食品饮料）：剩余 5000 → 最多 500 股
        order = rm.check(_buy_signal(5000, _SYM_B), pf, price=10.0)
        assert order is not None
        assert order.quantity <= 500

    def test_sector_full_rejects_same_sector(self) -> None:
        """行业满仓后拒绝同行业买入。"""
        pf = Portfolio.create(initial_cash=100000.0)
        # 茅台 + 五粮液 = 食品饮料，已达 30% 上限
        _apply_buy(pf, _SYM_A, 10.0, 1500, order_id=1)
        _apply_buy(pf, _SYM_B, 10.0, 1500, order_id=2)
        pf.update_market_price(_SYM_A, 10.0)
        pf.update_market_price(_SYM_B, 10.0)

        classifier = SectorClassifier()
        rules = PortfolioRiskRules(max_sector_weight=0.3)
        rm = PortfolioRiskManager(rules, sector_classifier=classifier)

        # 再买茅台（同行业）→ 被拒
        order = rm.check(_buy_signal(100, _SYM_A), pf, price=10.0)
        assert order is None

    def test_sector_limit_allows_different_sector(self) -> None:
        """行业满仓但仍允许不同行业买入。"""
        pf = Portfolio.create(initial_cash=100000.0)
        # 食品饮料满仓
        _apply_buy(pf, _SYM_A, 10.0, 3000, order_id=1)
        pf.update_market_price(_SYM_A, 10.0)

        classifier = SectorClassifier()
        rules = PortfolioRiskRules(max_sector_weight=0.3)
        rm = PortfolioRiskManager(rules, sector_classifier=classifier)

        # 买平安（非银金融）→ 不同行业，正常通过
        order = rm.check(_buy_signal(100, self._SYM_PINGAN), pf, price=10.0)
        assert order is not None
