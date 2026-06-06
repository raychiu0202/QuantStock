"""策略注册表测试。"""

from __future__ import annotations

import pytest

from qs.strategy.registry import get_strategy_class, list_strategies, registry


class TestRegistry:
    def test_builtin_strategies_registered(self) -> None:
        names = list_strategies()
        assert "ma_cross" in names
        assert "trend_breakout" in names
        assert "bollinger_revert" in names
        assert "combined" in names

    def test_get_strategy_class(self) -> None:
        from qs.strategy.builtin.ma_cross import MACrossStrategy

        cls = get_strategy_class("ma_cross")
        assert cls is MACrossStrategy

    def test_unknown_strategy_raises(self) -> None:
        with pytest.raises(KeyError, match="未知策略"):
            get_strategy_class("nonexistent")

    def test_custom_register(self) -> None:
        @registry.register("test_strategy_temp")
        class _Temp:
            pass

        assert get_strategy_class("test_strategy_temp") is _Temp
        del registry._map["test_strategy_temp"]
