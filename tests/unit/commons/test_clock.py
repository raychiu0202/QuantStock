"""T1.2.1: Clock / SystemClock / SimulatedClock 单元测试。

TDD 第 3 步：先写测试。本文件所有测试在实现存在前应当 FAIL。
覆盖目标：行覆盖率 ≥ 90%。

参考：qs/specs/T1.2.1-spec.md §6
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from inspect import isabstract
from zoneinfo import ZoneInfo

import pytest

# 触发 import 时若模块/类不存在，测试会以 ImportError 失败 —— 这是 TDD 期望状态。
from qs.commons.clock import Clock, SimulatedClock, SystemClock

SHANGHAI = ZoneInfo("Asia/Shanghai")
UTC = ZoneInfo("UTC")


# ============================================================
# SystemClock 测试（TS-1 ~ TS-4）
# ============================================================


class TestSystemClock:
    """SystemClock: 真实系统时钟。"""

    def test_now_returns_timezone_aware_datetime(self) -> None:
        """TS-1: now() 返回的 datetime 必须带 tzinfo。"""
        clock = SystemClock()
        dt = clock.now()
        assert isinstance(dt, datetime)
        assert dt.tzinfo is not None, "SystemClock.now() 必须返回 timezone-aware datetime"

    def test_default_timezone_is_shanghai(self) -> None:
        """TS-2: 默认时区 Asia/Shanghai（RULE-009）。"""
        clock = SystemClock()
        dt = clock.now()
        # ZoneInfo 比较用 key；构造时与 now() 中的 tzinfo 应等价
        assert dt.tzinfo == SHANGHAI, f"默认时区应为 Asia/Shanghai，实际 {dt.tzinfo!r}"

    def test_custom_timezone_supported(self) -> None:
        """TS-3: 可通过构造参数覆盖默认时区。"""
        clock = SystemClock(tz="UTC")
        dt = clock.now()
        assert dt.tzinfo == UTC, f"传入 UTC 应生效，实际 {dt.tzinfo!r}"

    def test_now_is_monotonic_non_decreasing(self) -> None:
        """TS-4: 两次 now() 调用，后者 ≥ 前者（允许相等，因系统时间分辨率）。"""
        clock = SystemClock()
        t1 = clock.now()
        # 微小延迟以保证非极端情况下 t2 > t1
        for _ in range(1000):
            pass
        t2 = clock.now()
        assert t2 >= t1, f"SystemClock 非单调：t1={t1} t2={t2}"

    def test_is_subclass_of_clock(self) -> None:
        """TS-31a: SystemClock 是 Clock 的子类。"""
        assert issubclass(SystemClock, Clock)
        assert isinstance(SystemClock(), Clock)


# ============================================================
# SimulatedClock —— 启动与推进（TS-10 ~ TS-14）
# ============================================================


class TestSimulatedClockAdvance:
    """SimulatedClock: 推进语义。"""

    def test_now_before_advance_raises_runtime_error(self) -> None:
        """TS-10: 未启动调 now() 必须抛 RuntimeError。"""
        clock = SimulatedClock()
        with pytest.raises(RuntimeError, match="advance_to"):
            clock.now()

    def test_after_advance_now_equals_advanced_time(self) -> None:
        """TS-11: advance_to(t1) 后 now() == t1。"""
        clock = SimulatedClock()
        t1 = datetime(2024, 1, 2, 9, 30, tzinfo=SHANGHAI)
        clock.advance_to(t1)
        assert clock.now() == t1

    def test_advance_to_later_time(self) -> None:
        """TS-12: 可推进到更晚的时间。"""
        clock = SimulatedClock()
        t1 = datetime(2024, 1, 2, 9, 30, tzinfo=SHANGHAI)
        t2 = t1 + timedelta(days=1)
        clock.advance_to(t1)
        clock.advance_to(t2)
        assert clock.now() == t2

    def test_advance_to_equal_time_raises_value_error(self) -> None:
        """TS-13: 推进到相等时间应抛 ValueError（严格单调）。"""
        clock = SimulatedClock()
        t1 = datetime(2024, 1, 2, 9, 30, tzinfo=SHANGHAI)
        clock.advance_to(t1)
        with pytest.raises(ValueError, match="单调|monotonic|倒退|earlier|equal"):
            clock.advance_to(t1)

    def test_advance_to_earlier_time_raises_value_error(self) -> None:
        """TS-14: 推进到更早时间应抛 ValueError。"""
        clock = SimulatedClock()
        t1 = datetime(2024, 1, 2, 9, 30, tzinfo=SHANGHAI)
        t0 = t1 - timedelta(seconds=1)
        clock.advance_to(t1)
        with pytest.raises(ValueError, match="单调|monotonic|倒退|earlier"):
            clock.advance_to(t0)

    def test_is_subclass_of_clock(self) -> None:
        """TS-31b: SimulatedClock 是 Clock 的子类。"""
        assert issubclass(SimulatedClock, Clock)
        assert isinstance(SimulatedClock(), Clock)


# ============================================================
# SimulatedClock —— 时区与类型校验（TS-20 ~ TS-22）
# ============================================================


class TestSimulatedClockTimezone:
    """SimulatedClock: 时区处理。"""

    def test_advance_to_naive_datetime_raises_type_error(self) -> None:
        """TS-20: 入参 naive datetime 必须抛 TypeError。"""
        clock = SimulatedClock()
        naive = datetime(2024, 1, 2, 9, 30)  # 没有 tzinfo
        with pytest.raises(TypeError, match="tzinfo|naive|timezone"):
            clock.advance_to(naive)

    def test_advance_to_accepts_different_timezone(self) -> None:
        """TS-21: 入参 dt 时区与 Clock tz 不同也可接受（按 Clock tz 转换存储）。

        思路：UTC 09:30 == Shanghai 17:30（差 8 小时）。
        SimulatedClock(tz=Shanghai).advance_to(UTC 09:30) 后 now() 应为 Shanghai 17:30。
        """
        clock = SimulatedClock(tz="Asia/Shanghai")
        utc_dt = datetime(2024, 1, 2, 9, 30, tzinfo=UTC)
        clock.advance_to(utc_dt)
        now = clock.now()
        # 期望存储为 Shanghai 时区表达
        assert now.tzinfo == SHANGHAI
        # 时刻等价（UTC 09:30 == Shanghai 17:30）
        assert now == utc_dt

    def test_now_always_in_clock_timezone(self) -> None:
        """TS-22: 无论 advance_to 入参什么时区，now() 返回的 datetime 总在 Clock tz 下。"""
        clock = SimulatedClock(tz="Asia/Shanghai")
        utc_dt = datetime(2024, 6, 1, 1, 0, tzinfo=UTC)  # 对应 Shanghai 09:00
        clock.advance_to(utc_dt)
        result = clock.now()
        assert result.tzinfo == SHANGHAI
        # 校验"时刻"一致：不同时区表达同一瞬间——用 astimezone 归一后再比较
        assert result.utcoffset() == timedelta(hours=8)
        assert result.astimezone(UTC) == utc_dt


# ============================================================
# Clock 抽象基类（TS-30）
# ============================================================


class TestClockAbstractBase:
    """Clock 抽象基类语义。"""

    def test_clock_is_abstract(self) -> None:
        """TS-30: Clock 不可实例化。"""
        assert isabstract(Clock), "Clock 必须是抽象基类"
        with pytest.raises(TypeError):
            Clock()  # type: ignore[abstract]

    def test_clock_defines_now_abstract(self) -> None:
        """Clock 必须声明抽象方法 now()。"""
        # 检查 __abstractmethods__ 中包含 'now'
        assert "now" in Clock.__abstractmethods__


# ============================================================
# 模块依赖约束（TS-40）
# ============================================================


class TestModuleDependencies:
    """架构约束：commons 不可依赖任何业务模块。"""

    def test_clock_module_does_not_import_business_modules(self) -> None:
        """TS-40: qs.commons.clock 的 import 集合不含 qs.market/strategy/..."""
        # 重新获取已加载的 clock 模块对象
        clock_mod = sys.modules.get("qs.commons.clock")
        assert clock_mod is not None, "qs.commons.clock 应已被 import"

        # 业务模块前缀列表（来自 architecture.md §5）
        forbidden_prefixes = (
            "qs.market",
            "qs.storage",
            "qs.strategy",
            "qs.portfolio",
            "qs.broker",
            "qs.risk",
            "qs.backtest",
            "qs.reporting",
            "qs.execution",
        )

        # 收集 clock.py 顶层 import 的所有模块名
        # 注：不依赖 sys.modules（其他测试可能已 import 业务模块，造成误判），
        # 改为读取源代码做静态扫描（更可靠）。
        import pathlib

        source = pathlib.Path(clock_mod.__file__).read_text(encoding="utf-8")
        for prefix in forbidden_prefixes:
            assert f"import {prefix}" not in source, (
                f"qs.commons.clock 不允许 import {prefix}（违反 architecture §5）"
            )
            assert f"from {prefix}" not in source, (
                f"qs.commons.clock 不允许 from {prefix} import（违反 architecture §5）"
            )
