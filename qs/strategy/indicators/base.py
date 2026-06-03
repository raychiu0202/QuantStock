"""T4.1.1: Indicator 抽象基类。

所有技术指标继承此基类，实现增量更新接口。

依赖约束（architecture §5）：
    strategy 可依赖 commons + market + portfolio（只读），不依赖其他业务模块。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

__all__ = ["Indicator"]


class Indicator(ABC):
    """技术指标抽象基类。

    使用方式::

        sma = SMA(period=20)
        for bar in data_feed:
            sma.update(bar.close)
            if sma.is_ready:
                print(sma.value)
    """

    @abstractmethod
    def update(self, value: float) -> None:
        """增量更新指标。"""

    @property
    @abstractmethod
    def value(self) -> float | None:
        """当前指标值（未就绪时返回 None）。"""

    @property
    @abstractmethod
    def is_ready(self) -> bool:
        """指标是否就绪（warm-up 期结束）。"""
