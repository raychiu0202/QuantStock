"""T3.2.2: FeeModel 单元测试。"""

from __future__ import annotations

from qs.broker.fees import FeeModel


class TestFeeModel:
    def test_buy_only_commission(self) -> None:
        """TS-1: 买入只收佣金。"""
        model = FeeModel(commission_rate=0.0003, stamp_duty_rate=0.001)
        result = model.calculate(10.0, 100, "buy")
        # commission = 10*100*0.0003 = 0.3
        assert abs(result.commission - 0.3) < 0.0001
        assert result.stamp_duty == 0.0

    def test_sell_commission_and_stamp(self) -> None:
        """TS-2: 卖出收佣金 + 印花税。"""
        model = FeeModel(commission_rate=0.0003, stamp_duty_rate=0.001)
        result = model.calculate(10.0, 100, "sell")
        # commission = 0.3, stamp = 10*100*0.001 = 1.0
        assert abs(result.commission - 0.3) < 0.0001
        assert abs(result.stamp_duty - 1.0) < 0.0001

    def test_default_rates(self) -> None:
        """TS-3: 默认费率 commission=0.0003, stamp=0.001。"""
        model = FeeModel()
        result = model.calculate(100.0, 100, "sell")
        # commission = 10000*0.0003 = 3.0
        # stamp = 10000*0.001 = 10.0
        assert abs(result.commission - 3.0) < 0.001
        assert abs(result.stamp_duty - 10.0) < 0.001

    def test_custom_rates(self) -> None:
        """TS-4: 自定义费率。"""
        model = FeeModel(commission_rate=0.001, stamp_duty_rate=0.002)
        result = model.calculate(10.0, 100, "sell")
        # commission = 1000*0.001 = 1.0, stamp = 1000*0.002 = 2.0
        assert abs(result.commission - 1.0) < 0.001
        assert abs(result.stamp_duty - 2.0) < 0.001
