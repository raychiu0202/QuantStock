"""T3.2.1: SlippageModel 抽象 + FixedSlippage。

R5: 买入 price × (1+rate)，卖出 price × (1-rate)。

依赖约束（architecture §5）：
    broker 可依赖 commons + market + portfolio，不依赖其他业务模块。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

__all__ = ["FixedSlippage", "SlippageModel"]


class SlippageModel(ABC):
    """滑点模型抽象基类。"""

    @abstractmethod
    def apply(self, price: float, side: str) -> float:
        """应用滑点到价格。

        Args:
            price: 原始价格。
            side: 交易方向（"buy" / "sell"）。

        Returns:
            含滑点的价格。
        """


class FixedSlippage(SlippageModel):
    """固定比例滑点模型。

    默认 rate=0.001（0.1%），对应 N4 决策。
    """

    def __init__(self, rate: float = 0.001) -> None:
        self._rate = rate

    def apply(self, price: float, side: str) -> float:
        if side == "buy":
            return price * (1 + self._rate)
        return price * (1 - self._rate)
