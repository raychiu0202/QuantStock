"""策略注册表 — 统一管理策略名称与类的映射。

使用方式::

    from qs.strategy.registry import registry, get_strategy_class, list_strategies

    # 查询
    cls = get_strategy_class("ma_cross")
    names = list_strategies()


    # 注册自定义策略
    @registry.register("my_strategy")
    class MyStrategy(Strategy): ...
"""

from __future__ import annotations

from collections.abc import Callable

__all__ = ["registry", "get_strategy_class", "list_strategies"]


class _StrategyRegistry:
    """策略注册表（name → class）。"""

    def __init__(self) -> None:
        self._map: dict[str, type] = {}

    def register(self, name: str) -> Callable[[type], type]:
        """装饰器：注册策略类。"""

        def decorator(cls: type) -> type:
            self._map[name] = cls
            return cls

        return decorator

    def get(self, name: str) -> type:
        """获取策略类，不存在则抛 KeyError。"""
        if name not in self._map:
            raise KeyError(f"未知策略: {name}，可用: {', '.join(sorted(self._map))}")
        return self._map[name]

    def names(self) -> list[str]:
        """返回所有已注册策略名称。"""
        return sorted(self._map.keys())


registry = _StrategyRegistry()


def get_strategy_class(name: str) -> type:
    """获取策略类。"""
    # 延迟注册内置策略（首次调用时注册）
    _ensure_builtin_registered()
    return registry.get(name)


def list_strategies() -> list[str]:
    """列出所有可用策略。"""
    _ensure_builtin_registered()
    return registry.names()


_BUILTIN_REGISTERED = False


def _ensure_builtin_registered() -> None:
    """首次调用时注册所有内置策略。"""
    global _BUILTIN_REGISTERED
    if _BUILTIN_REGISTERED:
        return
    _BUILTIN_REGISTERED = True

    # 内置策略注册
    from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy
    from qs.strategy.builtin.combined import CombinedStrategy
    from qs.strategy.builtin.ma_cross import MACrossStrategy
    from qs.strategy.builtin.ml_scoring import MLScoringStrategy
    from qs.strategy.builtin.ml_top_n import MLTopNStrategy
    from qs.strategy.builtin.momentum import MomentumStrategy
    from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

    registry._map["ma_cross"] = MACrossStrategy
    registry._map["trend_breakout"] = TrendBreakoutStrategy
    registry._map["bollinger_revert"] = BollingerRevertStrategy
    registry._map["combined"] = CombinedStrategy
    registry._map["momentum"] = MomentumStrategy
    registry._map["ml_scoring"] = MLScoringStrategy
    registry._map["ml_top_n"] = MLTopNStrategy
