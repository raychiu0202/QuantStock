"""因子计算引擎——多股多因子批量计算。

核心接口::

    engine = FactorEngine([MomentumFactor(20), RSIFactor(14)])
    result_df = engine.compute(ohlcv_df)

依赖约束：仅依赖 qs.factor.base + qs.storage + pandas/numpy。
"""

from __future__ import annotations

from qs.factor.base import Factor

__all__ = ["FactorEngine"]

import pandas as pd


class FactorEngine:
    """多因子批量计算引擎。

    Args:
        factors: 因子实例列表。
    """

    def __init__(self, factors: list[Factor] | None = None) -> None:
        self._factors: list[Factor] = factors or []
        self._factor_map: dict[str, Factor] = {f.name: f for f in self._factors}

    @property
    def factors(self) -> list[Factor]:
        """已注册的因子列表。"""
        return list(self._factors)

    @property
    def factor_names(self) -> list[str]:
        """已注册的因子名称列表。"""
        return list(self._factor_map.keys())

    def add_factor(self, factor: Factor) -> None:
        """注册一个因子。同名因子会被覆盖。"""
        if factor.name in self._factor_map:
            # 替换已有因子
            self._factors = [f if f.name != factor.name else factor for f in self._factors]
        else:
            self._factors.append(factor)
        self._factor_map[factor.name] = factor

    def remove_factor(self, name: str) -> None:
        """按名称移除一个因子。"""
        if name not in self._factor_map:
            raise KeyError(f"因子 {name!r} 不存在")
        del self._factor_map[name]
        self._factors = [f for f in self._factors if f.name != name]

    def compute(self, df: pd.DataFrame) -> pd.DataFrame:
        """批量计算所有因子，返回合并后的 DataFrame。

        Args:
            df: OHLCV DataFrame，至少包含列:
                ``date, open, high, low, close, volume``。

        Returns:
            原始 df 各列 + 所有因子列（列名 = 因子名）。
        """
        if not self._factors:
            return df.copy()

        results: list[pd.Series] = []
        for factor in self._factors:
            result = factor.compute(df)
            results.append(result.values.rename(result.name))

        factor_df = pd.concat(results, axis=1)
        return pd.concat([df.reset_index(drop=True), factor_df], axis=1)

    def compute_factors_only(self, df: pd.DataFrame) -> pd.DataFrame:
        """只返回因子列（不含原始 OHLCV 列）。"""
        if not self._factors:
            return pd.DataFrame(index=df.index)

        results: list[pd.Series] = []
        for factor in self._factors:
            result = factor.compute(df)
            results.append(result.values.rename(result.name))

        return pd.concat(results, axis=1)
