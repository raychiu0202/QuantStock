"""冒烟测试：验证 T1.1.1 项目骨架可被加载。

本测试是 Phase 1 第一个测试，验证：
- qs 顶层包可以被 import
- __version__ 元数据存在
- pyproject.toml 中声明的核心依赖可被 import（不深测功能）

任何一项失败都说明项目骨架未正确建立。
"""


def test_qs_package_importable() -> None:
    """T1.1.1: qs 顶层包可以被 import，且 __version__ 已声明。"""
    import qs

    assert hasattr(qs, "__version__")
    assert qs.__version__ == "0.1.0"


def test_runtime_dependencies_importable() -> None:
    """T1.1.1: requirements.txt 中的核心运行时依赖可被 import。

    不测试功能，仅测试 import 不报错（证明依赖已正确安装）。
    """
    import akshare  # noqa: F401
    import click  # noqa: F401
    import loguru  # noqa: F401
    import numpy  # noqa: F401
    import pandas  # noqa: F401
    import pyarrow  # noqa: F401
    import pydantic  # noqa: F401
    import pydantic_settings  # noqa: F401
    import quantstats  # noqa: F401


def test_dev_dependencies_importable() -> None:
    """T1.1.1: requirements-dev.txt 中的开发依赖可被 import。"""
    import mypy  # noqa: F401  # 注意：mypy 通常不直接 import，但包应已安装
    import pytest  # noqa: F401
    import ruff  # noqa: F401
