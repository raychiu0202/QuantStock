"""因子抽象基类 + FactorResult。

Factor 是无状态的计算单元：接收 DataFrame（OHLCV），输出一列因子值。
与 Strategy 的增量式 on_bar 不同，Factor 采用批量式设计——
一次性计算整个时间窗口的因子值，适合离线研究/选股。

依赖约束（architecture §5）：
    factor 仅依赖 commons + market + storage，不依赖策略/风控/回测等业务模块。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import pandas as pd

__all__ = ["Factor", "FactorResult"]


@dataclass(frozen=True)
class FactorResult:
    """因子计算结果。

    Attributes:
        name:   因子名称（如 ``"momentum_1m"``）。
        values: 因子值 Series，索引与输入 DataFrame 行对齐。
    """

    name: str
    values: pd.Series

    def to_frame(self) -> pd.DataFrame:
        """转成单列 DataFrame（列名 = 因子名）。"""
        return self.values.to_frame(name=self.name)


class Factor(ABC):
    """因子抽象基类。

    子类只需实现:

    1. ``name`` 属性 —— 因子标识（如 ``"momentum_1m"``）
    2. ``compute(df)`` 方法 —— 接收 OHLCV DataFrame，返回 FactorResult

    使用方式::

        class Momentum1M(Factor):
            @property
            def name(self) -> str:
                return "momentum_1m"

            def compute(self, df: pd.DataFrame) -> FactorResult:
                ret = df["close"].pct_change(20)
                return FactorResult(name=self.name, values=ret)
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """因子名称（唯一标识）。"""

    @abstractmethod
    def compute(self, df: pd.DataFrame) -> FactorResult:
        """批量计算因子值。

        Args:
            df: OHLCV DataFrame，至少包含列:
                ``date, open, high, low, close, volume``。

        Returns:
            FactorResult，values 索引与 df 行对齐。
        """

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name!r})"
