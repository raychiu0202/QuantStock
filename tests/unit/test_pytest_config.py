"""T1.3.1: pytest 配置验证测试。

验证 pyproject.toml 中的 pytest/cov 配置正确。
"""

from __future__ import annotations

import tomllib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PYPROJECT_TOML = PROJECT_ROOT / "pyproject.toml"


class TestPytestConfig:
    def test_pyproject_has_pytest_ini_options(self) -> None:
        """pyproject.toml 必须含 [tool.pytest.ini_options] 节。"""
        with PYPROJECT_TOML.open("rb") as f:
            data = tomllib.load(f)
        assert "pytest" in data.get("tool", {}), "缺少 [tool.pytest.ini_options]"

    def test_pytest_testpaths_configured(self) -> None:
        """testpaths 必须指向 tests/。"""
        with PYPROJECT_TOML.open("rb") as f:
            data = tomllib.load(f)
        pytest_cfg = data["tool"]["pytest"]["ini_options"]
        assert "testpaths" in pytest_cfg
        assert "tests" in pytest_cfg["testpaths"]


class TestCoverageConfig:
    def test_pyproject_has_coverage_report_section(self) -> None:
        """pyproject.toml 必须含 [tool.coverage.report]。"""
        with PYPROJECT_TOML.open("rb") as f:
            data = tomllib.load(f)
        assert "coverage" in data.get("tool", {})
        assert "report" in data["tool"]["coverage"]

    def test_coverage_fail_under_at_least_75(self) -> None:
        """覆盖率门槛 fail_under >= 75（DEC-031）。"""
        with PYPROJECT_TOML.open("rb") as f:
            data = tomllib.load(f)
        fail_under = data["tool"]["coverage"]["report"].get("fail_under", 0)
        assert fail_under >= 75, f"fail_under={fail_under}，要求 >= 75（DEC-031）"
