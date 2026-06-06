"""qs/risk/position_sizing.py 单元测试。"""

from __future__ import annotations

from qs.risk.position_sizing import PositionSizeConfig, PositionSizer


class TestFixedPct:
    def test_calculates_correct_quantity(self) -> None:
        """TPS-1: 固定比例计算正确。"""
        sizer = PositionSizer(PositionSizeConfig(method="fixed_pct", fixed_pct=0.20))
        # 权益 100000，价格 10.0，比例 20% → 可用 20000 → 2000 股 → 20 手
        assert sizer.calculate(equity=100000.0, price=10.0) == 2000

    def test_rounds_down_to_hundred(self) -> None:
        """TPS-4: 结果为 100 整数倍（向下取整）。"""
        sizer = PositionSizer(PositionSizeConfig(method="fixed_pct", fixed_pct=0.20))
        # 20000 / 15 = 1333.33 → 1300
        assert sizer.calculate(equity=100000.0, price=15.0) == 1300


class TestRiskPct:
    def test_calculates_correct_quantity(self) -> None:
        """TPS-2: 风险比例计算正确。"""
        sizer = PositionSizer(
            PositionSizeConfig(method="risk_pct", risk_per_trade=0.02, stop_loss_pct=0.05)
        )
        # 权益 100000，每笔风险 2% = 2000 元
        # 止损 5% → 每股风险 10 * 0.05 = 0.5 元
        # 数量 = 2000 / 0.5 = 4000 股
        assert sizer.calculate(equity=100000.0, price=10.0) == 4000

    def test_with_small_risk(self) -> None:
        """风险很小时返回合理数量。"""
        sizer = PositionSizer(
            PositionSizeConfig(method="risk_pct", risk_per_trade=0.01, stop_loss_pct=0.10)
        )
        # 风险 1000 元，每股风险 10 * 0.10 = 1.0
        # 数量 = 1000 / 1.0 = 1000
        assert sizer.calculate(equity=100000.0, price=10.0) == 1000


class TestATR:
    def test_calculates_correct_quantity(self) -> None:
        """TPS-3: ATR 仓位计算正确。"""
        sizer = PositionSizer(
            PositionSizeConfig(method="atr", risk_per_trade=0.02, atr_multiplier=2.0)
        )
        # 权益 100000，风险 2% = 2000 元
        # ATR=0.5，止损距离 = 2 * 0.5 = 1.0 元
        # 数量 = 2000 / 1.0 = 2000
        assert sizer.calculate(equity=100000.0, price=10.0, atr=0.5) == 2000

    def test_high_atr_reduces_position(self) -> None:
        """ATR 高时仓位减小。"""
        sizer = PositionSizer(
            PositionSizeConfig(method="atr", risk_per_trade=0.02, atr_multiplier=2.0)
        )
        # ATR=1.0 → 止损距离 2.0 → 数量 = 2000 / 2.0 = 1000
        assert sizer.calculate(equity=100000.0, price=10.0, atr=1.0) == 1000


class TestEdgeCases:
    def test_zero_price_returns_zero(self) -> None:
        """TPS-5: 价格为 0 返回 0。"""
        sizer = PositionSizer()
        assert sizer.calculate(equity=100000.0, price=0.0) == 0

    def test_insufficient_equity_returns_zero(self) -> None:
        """TPS-6: 权益不足返回 0。"""
        sizer = PositionSizer(PositionSizeConfig(method="fixed_pct", fixed_pct=0.20))
        # 权益 50，价格 10 → 可用 10 → 买不到 100 股
        assert sizer.calculate(equity=50.0, price=10.0) == 0

    def test_atr_method_without_atr_uses_default(self) -> None:
        """ATR 方法未提供 ATR 时使用 stop_loss_pct 作为后备。"""
        sizer = PositionSizer(
            PositionSizeConfig(method="atr", risk_per_trade=0.02, stop_loss_pct=0.05)
        )
        # ATR=None → 用 stop_loss_pct: 每股风险 = 10 * 0.05 = 0.5
        # 数量 = 2000 / 0.5 = 4000
        assert sizer.calculate(equity=100000.0, price=10.0, atr=None) == 4000
