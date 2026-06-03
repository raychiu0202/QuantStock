"""T3.2.1: SlippageModel + FixedSlippage 单元测试。"""

from __future__ import annotations

import pytest

from qs.broker.slippage import FixedSlippage, SlippageModel


class TestSlippageModelABC:
    def test_cannot_instantiate(self) -> None:
        """TS-5: ABC 不可实例化。"""
        with pytest.raises(TypeError):
            SlippageModel()  # type: ignore[abstract]


class TestFixedSlippage:
    def test_buy_adds_slippage(self) -> None:
        """TS-1: 买入加滑点。"""
        model = FixedSlippage(rate=0.001)
        result = model.apply(10.0, "buy")
        assert abs(result - 10.01) < 0.0001

    def test_sell_subtracts_slippage(self) -> None:
        """TS-2: 卖出减滑点。"""
        model = FixedSlippage(rate=0.001)
        result = model.apply(10.0, "sell")
        assert abs(result - 9.99) < 0.0001

    def test_default_rate(self) -> None:
        """TS-3: 默认 rate=0.001。"""
        model = FixedSlippage()
        result = model.apply(100.0, "buy")
        assert abs(result - 100.1) < 0.001

    def test_custom_rate(self) -> None:
        """TS-4: 自定义 rate。"""
        model = FixedSlippage(rate=0.005)
        result = model.apply(100.0, "buy")
        assert abs(result - 100.5) < 0.001
