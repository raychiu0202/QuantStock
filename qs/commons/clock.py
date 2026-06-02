"""T1.2.1: 时间服务抽象与实现。

提供三件套：
    - ``Clock``          —— 抽象基类，统一时间查询接口
    - ``SystemClock``    —— 真实系统时钟（实盘 Phase 3+ 使用）
    - ``SimulatedClock`` —— 模拟时钟（回测引擎显式推进）

设计动机（PRIN-008 回测与实盘统一）：
    回测时时间是"假装推进"的——所有领域对象（Strategy / RiskManager / Broker ...）
    必须通过 ``Clock`` 查询时间，禁止直接调用 ``datetime.now()``，否则回测与实盘
    行为会分叉。

规则：
    - RULE-009 时区默认 ``Asia/Shanghai``，构造参数 ``tz`` 可覆盖。
    - 所有返回的 ``datetime`` 必须 timezone-aware。
    - ``SimulatedClock.advance_to(dt)`` 严格单调递增；倒退 / 相等均拒绝。

依赖约束（architecture.md §5）：
    本模块不依赖任何 ``qs.*`` 业务模块，仅依赖 Python 标准库。

参考：qs/specs/T1.2.1-spec.md
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import ClassVar
from zoneinfo import ZoneInfo

__all__ = ["Clock", "SystemClock", "SimulatedClock"]


class Clock(ABC):
    """时间服务抽象基类。

    所有领域对象通过 ``Clock`` 查询当前时刻；不允许直接调用 ``datetime.now()``。
    回测使用 :class:`SimulatedClock`，实盘使用 :class:`SystemClock`——业务代码对
    切换无感（PRIN-008）。

    默认时区 ``Asia/Shanghai``（RULE-009），子类构造参数 ``tz`` 可覆盖。
    """

    @abstractmethod
    def now(self) -> datetime:
        """返回当前时刻，必须 timezone-aware。

        Returns:
            带时区的 ``datetime`` 实例。
        """


class SystemClock(Clock):
    """真实系统时钟。

    Phase 1 仅做最小实现。Phase 3+ 接入实盘时无需改 API。

    Attributes:
        _tz: 目标时区（``zoneinfo.ZoneInfo`` 实例）。
    """

    def __init__(self, tz: str = "Asia/Shanghai") -> None:
        """初始化系统时钟。

        Args:
            tz: IANA 时区名（如 ``"Asia/Shanghai"``、``"UTC"``）。
                非法名称由 ``zoneinfo.ZoneInfo`` 自身抛
                ``zoneinfo.ZoneInfoNotFoundError``。
        """
        self._tz = ZoneInfo(tz)

    def now(self) -> datetime:
        """返回系统当前时刻（带时区）。

        Returns:
            以构造时区表达的当前 ``datetime``。
        """
        return datetime.now(tz=self._tz)


class SimulatedClock(Clock):
    """模拟时钟（回测专用）。

    时间由回测引擎通过 :meth:`advance_to` 显式推进。

    约束：
        - 未启动时调 :meth:`now` → ``RuntimeError``
        - :meth:`advance_to` 严格单调递增；倒退 / 相等 → ``ValueError``
        - 入参必须 timezone-aware；naive datetime → ``TypeError``

    Attributes:
        _tz:       目标时区。
        _current:  当前模拟时刻；``None`` 表示尚未启动。
    """

    _UNINITIALIZED_ERROR: ClassVar[str] = "SimulatedClock 尚未启动，请先调用 advance_to(dt)"

    def __init__(self, tz: str = "Asia/Shanghai") -> None:
        """初始化模拟时钟。

        Args:
            tz: IANA 时区名；默认 ``Asia/Shanghai``（RULE-009）。
        """
        self._tz = ZoneInfo(tz)
        self._current: datetime | None = None

    def now(self) -> datetime:
        """返回当前模拟时刻。

        Returns:
            以构造时区表达的 ``datetime``。

        Raises:
            RuntimeError: 尚未调用 ``advance_to`` 启动时钟。
        """
        if self._current is None:
            raise RuntimeError(self._UNINITIALIZED_ERROR)
        return self._current

    def advance_to(self, dt: datetime) -> None:
        """将时钟推进到指定时刻。

        入参时区可与 Clock 自身时区不同——内部以 Clock 时区表达存储，但表达的是
        同一时刻（``dt.astimezone(self._tz)``）。

        Args:
            dt: 目标时刻，必须带 ``tzinfo``。

        Raises:
            TypeError: ``dt`` 没有 ``tzinfo``（naive datetime）。
            ValueError: ``dt`` 不大于当前模拟时间（违反单调）。
        """
        if dt.tzinfo is None:
            raise TypeError(
                "advance_to(dt) 要求 dt 必须是 timezone-aware datetime，"
                "收到 naive datetime——请显式附加 tzinfo（RULE-009）。"
            )

        # 归一到 Clock 自身时区表达（保留同一瞬间）
        normalized = dt.astimezone(self._tz) if dt.tzinfo != self._tz else dt

        if self._current is not None and normalized <= self._current:
            raise ValueError(
                f"SimulatedClock 必须严格单调递增："
                f"当前={self._current.isoformat()}，"
                f"入参={normalized.isoformat()}（已归一到 {self._tz.key}）。"
            )

        self._current = normalized
