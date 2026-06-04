"""因子模块——因子引擎 + 内置因子 + 存储。

依赖约束：仅依赖 commons + market + storage。
"""

from qs.factor.base import Factor, FactorResult

__all__ = ["Factor", "FactorResult"]
