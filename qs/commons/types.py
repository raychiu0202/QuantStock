"""T1.2.4: 全项目共享值对象类型。

定义 4 个类型，供 market / portfolio / broker / risk / strategy 等模块复用：

- ``Symbol``     标的代码（NewType 别名）
- ``Percentage``  百分比（NewType 别名，0.03 = 3%）
- ``Lots``        A 股手数（frozen dataclass，1 手 = 100 股，RULE-001）
- ``Money``       金额元（frozen dataclass，含算术运算）

设计原则（PRIN-001 大道至简）：
    Symbol / Percentage 用 NewType 轻量别名，不封装成 dataclass。
    Lots / Money 用 frozen dataclass，因为需要校验和运算。

依赖约束（architecture.md §5）：
    本模块不依赖任何 ``qs.*`` 业务模块，仅依赖标准库。

参考：qs/specs/T1.2.4-spec.md
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import NewType

__all__ = ["Symbol", "Percentage", "Lots", "Money"]

# 轻量别名——提高可读性，不增加运行时开销
Symbol = NewType("Symbol", str)
Percentage = NewType("Percentage", float)


@dataclass(frozen=True)
class Lots:
    """A 股手数（1 手 = 100 股）。不可变。

    RULE-001: A 股买入数量必须是 100 的整数倍。

    Attributes:
        value: 手数（非负整数）。
    """

    value: int

    @property
    def shares(self) -> int:
        """换算为股数。"""
        return self.value * 100

    def __post_init__(self) -> None:
        if self.value < 0:
            raise ValueError(f"手数不能为负，收到 {self.value}")


@dataclass(frozen=True)
class Money:
    """金额（元）。不可变。支持加减乘运算。

    Attributes:
        amount: 金额，单位元（非负浮点数）。
    """

    amount: float

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError(f"金额不能为负，收到 {self.amount}")

    def __add__(self, other: Money) -> Money:
        return Money(self.amount + other.amount)

    def __sub__(self, other: Money) -> Money:
        result = self.amount - other.amount
        if result < 0:
            raise ValueError(f"减法结果不能为负：{self.amount} - {other.amount} = {result}")
        return Money(result)

    def __mul__(self, factor: float) -> Money:
        result = self.amount * factor
        if result < 0:
            raise ValueError(f"乘法结果不能为负：{self.amount} * {factor} = {result}")
        return Money(result)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        return self.amount == other.amount
