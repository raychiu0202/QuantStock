"""T1.1.3: 验证 ruff / mypy / pre-commit 配置文件存在且语法正确。

本测试不验证 lint/type 规则本身（那是工具的职责），
只验证配置文件结构正确，避免配置丢失或格式错误。
"""

from __future__ import annotations

import tomllib
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PYPROJECT_TOML = PROJECT_ROOT / "pyproject.toml"
PRECOMMIT_YAML = PROJECT_ROOT / ".pre-commit-config.yaml"


def test_pyproject_has_ruff_section() -> None:
    """T1.1.3: pyproject.toml 必须含 [tool.ruff] 节。"""
    with PYPROJECT_TOML.open("rb") as f:
        data = tomllib.load(f)
    assert "tool" in data, "pyproject.toml 缺少 [tool] 节"
    assert "ruff" in data["tool"], "pyproject.toml 缺少 [tool.ruff] 节"


def test_pyproject_has_ruff_lint_section() -> None:
    """T1.1.3: pyproject.toml 必须含 [tool.ruff.lint] 节，且声明 select 规则集。"""
    with PYPROJECT_TOML.open("rb") as f:
        data = tomllib.load(f)
    ruff = data["tool"]["ruff"]
    assert "lint" in ruff, "pyproject.toml 缺少 [tool.ruff.lint] 节"
    assert "select" in ruff["lint"], "[tool.ruff.lint] 缺少 select 字段"
    select = ruff["lint"]["select"]
    # 必选规则集
    required = {"E", "F", "I", "N", "UP", "B", "SIM"}
    assert required.issubset(set(select)), f"ruff select 必须包含 {required}，实际 {select}"


def test_pyproject_has_ruff_target_version() -> None:
    """T1.1.3: ruff 必须显式声明 Python 目标版本（避免依赖运行环境）。"""
    with PYPROJECT_TOML.open("rb") as f:
        data = tomllib.load(f)
    ruff = data["tool"]["ruff"]
    assert "target-version" in ruff, "[tool.ruff] 缺少 target-version"
    assert ruff["target-version"].startswith("py3"), "target-version 应为 py3xx 格式"


def test_pyproject_has_mypy_section() -> None:
    """T1.1.3: pyproject.toml 必须含 [tool.mypy] 节。"""
    with PYPROJECT_TOML.open("rb") as f:
        data = tomllib.load(f)
    assert "mypy" in data["tool"], "pyproject.toml 缺少 [tool.mypy] 节"


def test_pyproject_has_mypy_overrides_for_core_domain() -> None:
    """T1.1.3: mypy 必须为核心域 6 个模块配置 strict overrides（DEC-026）。

    核心域：market / portfolio / broker / risk / strategy / backtest
    """
    with PYPROJECT_TOML.open("rb") as f:
        data = tomllib.load(f)
    mypy = data["tool"]["mypy"]
    assert "overrides" in mypy, "[tool.mypy] 缺少 overrides 字段"

    # 收集所有 override 中声明的 module 模式
    declared_modules: set[str] = set()
    for override in mypy["overrides"]:
        modules = override.get("module", [])
        if isinstance(modules, str):
            modules = [modules]
        declared_modules.update(modules)

    # 检查核心域 6 个模块都被覆盖（允许 qs.xxx.* 通配）
    core_modules = {"market", "portfolio", "broker", "risk", "strategy", "backtest"}
    for mod in core_modules:
        pattern = f"qs.{mod}.*"
        assert pattern in declared_modules, f"mypy overrides 未覆盖核心域模块 {pattern}（DEC-026）"


def test_precommit_yaml_exists() -> None:
    """T1.1.3: .pre-commit-config.yaml 必须存在。"""
    assert PRECOMMIT_YAML.exists(), ".pre-commit-config.yaml 不存在"


def test_precommit_yaml_is_valid_yaml() -> None:
    """T1.1.3: .pre-commit-config.yaml 必须是有效 YAML，且至少含一个 repo。"""
    with PRECOMMIT_YAML.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    assert isinstance(data, dict), "pre-commit 配置根必须是字典"
    assert "repos" in data, "pre-commit 配置缺少 repos 字段"
    assert isinstance(data["repos"], list), "repos 必须是列表"
    assert len(data["repos"]) > 0, "repos 不能为空"


def test_precommit_includes_ruff_and_mypy() -> None:
    """T1.1.3: pre-commit 必须包含 ruff（lint+format）与 mypy hooks。"""
    with PRECOMMIT_YAML.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    hook_ids: list[str] = []
    for repo in data["repos"]:
        for hook in repo.get("hooks", []):
            hook_ids.append(hook["id"])

    # 必须包含 ruff（lint）+ ruff-format + mypy
    assert "ruff" in hook_ids, "pre-commit 缺少 ruff hook"
    assert "ruff-format" in hook_ids, "pre-commit 缺少 ruff-format hook"
    assert "mypy" in hook_ids, "pre-commit 缺少 mypy hook"
