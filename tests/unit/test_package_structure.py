"""T1.1.2: 验证 qs 包结构骨架完整。

测试目标：
- 全部 14 个子包（10 个一级 + 4 个嵌套）可被 Python import 系统识别
- 每个子包的 __init__.py 含 docstring（非空）

任何一项失败都说明 T1.1.2 未完成。
"""

from __future__ import annotations

import importlib

import pytest

# 子包清单（与 architecture.md §4 完全一致）
EXPECTED_SUBPACKAGES: list[str] = [
    # 一级子包（10 个）
    "qs.commons",
    "qs.market",
    "qs.storage",
    "qs.strategy",
    "qs.portfolio",
    "qs.broker",
    "qs.risk",
    "qs.backtest",
    "qs.reporting",
    "qs.execution",
    # 嵌套子包（4 个）
    "qs.market.loaders",
    "qs.strategy.indicators",
    "qs.strategy.builtin",
    "qs.execution.cli",
]


@pytest.mark.parametrize("package_name", EXPECTED_SUBPACKAGES)
def test_subpackage_importable(package_name: str) -> None:
    """T1.1.2: 每个声明的子包必须可以被 import。"""
    module = importlib.import_module(package_name)
    assert module is not None, f"无法导入子包: {package_name}"


@pytest.mark.parametrize("package_name", EXPECTED_SUBPACKAGES)
def test_subpackage_has_docstring(package_name: str) -> None:
    """T1.1.2: 每个子包的 __init__.py 必须有 docstring（说明模块职责）。"""
    module = importlib.import_module(package_name)
    assert module.__doc__ is not None and module.__doc__.strip() != "", (
        f"子包 {package_name} 的 __init__.py 缺少 docstring"
    )


def test_expected_subpackage_count() -> None:
    """T1.1.2: 子包总数必须等于 14（与 architecture.md §4 一致）。

    如果未来扩展架构，请同步更新 EXPECTED_SUBPACKAGES 与 architecture.md。
    """
    assert len(EXPECTED_SUBPACKAGES) == 14, "EXPECTED_SUBPACKAGES 数量与预期不符"
