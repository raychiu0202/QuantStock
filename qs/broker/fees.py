"""T3.2.2: FeeModel — 佣金 + 印花税计算。

R4: 佣金买卖都收（默认万分之三）。
R3: 印花税仅卖出时收取（默认千分之一）。

依赖约束（architecture §5）：
    broker 可依赖 commons + market + portfolio，不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["FeeModel", "FeeResult"]


@dataclass(frozen=True)
class FeeResult:
    """费用计算结果。"""

    commission: float
    stamp_duty: float


class FeeModel:
    """佣金 + 印花税计算模型。

    默认值对应 N5 决策（佣金万分之三 + 印花税千分之一）。
    """

    def __init__(
        self,
        commission_rate: float = 0.0003,
        stamp_duty_rate: float = 0.001,
    ) -> None:
        self._commission_rate = commission_rate
        self._stamp_duty_rate = stamp_duty_rate

    def calculate(self, price: float, quantity: int, side: str) -> FeeResult:
        """计算交易费用。

        Args:
            price: 成交价格。
            quantity: 成交数量。
            side: 交易方向（"buy" / "sell"）。

        Returns:
            FeeResult 含佣金和印花税。
        """
        amount = price * quantity
        commission = amount * self._commission_rate
        stamp_duty = amount * self._stamp_duty_rate if side == "sell" else 0.0
        return FeeResult(commission=commission, stamp_duty=stamp_duty)
