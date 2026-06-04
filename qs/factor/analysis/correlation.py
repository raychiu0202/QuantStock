"""因子相关性分析 + 冗余检测。

计算因子间的相关系数矩阵，检测高度相关的冗余因子对。

依赖约束：仅依赖 qs.factor.base + pandas/numpy。
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

__all__ = ["FactorCorrelation", "RedundantPair"]


@dataclass(frozen=True)
class RedundantPair:
    """冗余因子对。

    Attributes:
        factor_a:     因子 A 名称。
        factor_b:     因子 B 名称。
        correlation:  相关系数值。
    """

    factor_a: str
    factor_b: str
    correlation: float


class FactorCorrelation:
    """因子相关性分析器。

    Args:
        threshold: 判定冗余的 |相关系数| 阈值（默认 0.7）。
    """

    def __init__(self, threshold: float = 0.7) -> None:
        if not 0 < threshold <= 1:
            raise ValueError(f"threshold 必须在 (0, 1]，收到 {threshold}")
        self._threshold = threshold

    @property
    def threshold(self) -> float:
        return self._threshold

    def correlation_matrix(self, factor_df: pd.DataFrame) -> pd.DataFrame:
        """计算因子间 Spearman 相关系数矩阵。

        Args:
            factor_df: 因子值 DataFrame（列 = 因子名，行 = 日期）。

        Returns:
            相关系数矩阵 DataFrame。
        """
        return factor_df.corr(method="spearman")

    def find_redundant(self, factor_df: pd.DataFrame) -> list[RedundantPair]:
        """找出冗余因子对（|相关系数| > threshold）。

        Args:
            factor_df: 因子值 DataFrame。

        Returns:
            冗余因子对列表，按 |相关系数| 降序排列。
        """
        corr = self.correlation_matrix(factor_df)
        pairs: list[RedundantPair] = []
        cols = corr.columns

        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                val: float = float(corr.iloc[i, j])  # type: ignore[arg-type]
                if abs(val) > self._threshold:
                    pairs.append(
                        RedundantPair(
                            factor_a=cols[i],
                            factor_b=cols[j],
                            correlation=val,
                        )
                    )

        pairs.sort(key=lambda p: abs(p.correlation), reverse=True)
        return pairs

    def drop_redundant(
        self,
        factor_df: pd.DataFrame,
        keep: str | None = None,
    ) -> pd.DataFrame:
        """移除冗余因子，每组只保留一个。

        Args:
            factor_df: 因子值 DataFrame。
            keep:      优先保留的因子名（同组中优先保留此因子）。

        Returns:
            去冗余后的 DataFrame。
        """
        redundant = self.find_redundant(factor_df)
        if not redundant:
            return factor_df.copy()

        # 构建并查集：哪些因子属于同一冗余组
        drop_set: set[str] = set()
        for pair in redundant:
            if pair.factor_a in drop_set or pair.factor_b in drop_set:
                continue
            # 保留 keep 指定的因子，否则保留第一个
            if keep and pair.factor_b == keep:
                drop_set.add(pair.factor_a)
            else:
                drop_set.add(pair.factor_b)

        keep_cols = [c for c in factor_df.columns if c not in drop_set]
        return factor_df[keep_cols]
