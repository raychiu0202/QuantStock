"""顶层 conftest.py — 全项目共享 pytest fixture。

本文件由 pytest 自动加载，所有测试目录共享。
"""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture()
def project_root() -> Path:
    """项目根目录（pyproject.toml 所在目录）。"""
    return Path(__file__).resolve().parent.parent


@pytest.fixture()
def tmp_data_dir(tmp_path: Path) -> Path:
    """临时数据目录（模拟 ./data）。"""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    return data_dir
