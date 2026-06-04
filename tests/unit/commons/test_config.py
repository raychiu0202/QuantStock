"""T1.2.3: Settings 配置类单元测试。

TDD 第 3 步：先写测试。
覆盖目标：行覆盖率 ≥ 90%。

参考：qs/specs/T1.2.3-spec.md §4
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from qs.commons.config import Settings

# ============================================================
# 默认值（TS-1）
# ============================================================


class TestDefaults:
    """Settings 无参构造的默认值。"""

    def test_default_data_dir(self) -> None:
        """data_dir 默认为 ./data。"""
        s = Settings()
        assert s.data_dir == Path("./data")

    def test_default_timezone(self) -> None:
        """timezone 默认 Asia/Shanghai（RULE-009）。"""
        s = Settings()
        assert s.timezone == "Asia/Shanghai"

    def test_default_log_level(self) -> None:
        """log_level 默认 INFO。"""
        s = Settings()
        assert s.log_level == "INFO"

    def test_default_log_dir_under_home(self) -> None:
        """log_dir 默认在 ~/.qs/logs 下。"""
        s = Settings()
        assert ".qs" in str(s.log_dir)
        assert "logs" in str(s.log_dir)


# ============================================================
# 显式传参覆盖（TS-2 / TS-6 / TS-7）
# ============================================================


class TestExplicitOverride:
    """构造时显式传参覆盖默认值。"""

    def test_override_data_dir(self) -> None:
        """TS-2: data_dir 可通过构造参数覆盖。"""
        s = Settings(data_dir=Path("/tmp/custom_data"))
        assert s.data_dir == Path("/tmp/custom_data")

    def test_override_timezone(self) -> None:
        """TS-6: timezone 可覆盖。"""
        s = Settings(timezone="UTC")
        assert s.timezone == "UTC"

    def test_override_log_level(self) -> None:
        """TS-7: log_level 可覆盖。"""
        s = Settings(log_level="DEBUG")
        assert s.log_level == "DEBUG"


# ============================================================
# 环境变量覆盖（TS-3）
# ============================================================


class TestEnvOverride:
    """环境变量 QS_ 前缀覆盖默认值。"""

    def test_env_var_overrides_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """TS-3: QS_DATA_DIR 环境变量覆盖默认 data_dir。"""
        monkeypatch.setenv("QS_DATA_DIR", "/env/data")
        s = Settings()
        assert s.data_dir == Path("/env/data")


# ============================================================
# TOML 文件覆盖（TS-4）
# ============================================================


class TestTomlOverride:
    """TOML 配置文件加载。"""

    def test_toml_file_overrides_defaults(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """TS-4: qs.toml 中的值覆盖默认值。"""
        toml_file = tmp_path / "qs.toml"
        toml_file.write_text(
            'data_dir = "/toml/data"\ntimezone = "UTC"\nlog_level = "DEBUG"\n',
            encoding="utf-8",
        )
        # chdir 到 tmp_path 使 Settings 找到 qs.toml
        monkeypatch.chdir(tmp_path)
        s = Settings()
        assert s.data_dir == Path("/toml/data")
        assert s.timezone == "UTC"
        assert s.log_level == "DEBUG"


# ============================================================
# 优先级（TS-5）
# ============================================================


class TestPriority:
    """显式传参 > 环境变量 > TOML > 默认值。"""

    def test_explicit_overrides_env(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """TS-5a: 显式传参优先于环境变量。"""
        monkeypatch.setenv("QS_TIMEZONE", "Europe/London")
        s = Settings(timezone="UTC")
        assert s.timezone == "UTC"

    def test_env_overrides_toml(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        """TS-5b: 环境变量优先于 TOML。"""
        toml_file = tmp_path / "qs.toml"
        toml_file.write_text('log_level = "WARNING"\n', encoding="utf-8")
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("QS_LOG_LEVEL", "ERROR")
        s = Settings()
        assert s.log_level == "ERROR"


# ============================================================
# 模块依赖（TS-8）
# ============================================================


class TestModuleDependencies:
    """架构约束：commons 不依赖业务模块。"""

    def test_config_module_does_not_import_business_modules(self) -> None:
        """TS-8: qs.commons.config 源码不含 qs.market/strategy/..."""
        import pathlib

        mod = sys.modules.get("qs.commons.config")
        assert mod is not None
        source = pathlib.Path(mod.__file__).read_text(encoding="utf-8")

        forbidden = (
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
        for prefix in forbidden:
            assert f"import {prefix}" not in source
            assert f"from {prefix}" not in source


# ============================================================
# Phase 3: mode 字段（TS-9）
# ============================================================


class TestModeField:
    """运行模式配置。"""

    def test_default_mode_is_backtest(self) -> None:
        """TS-9a: 默认 mode 为 backtest。"""
        s = Settings()
        assert s.mode == "backtest"

    def test_explicit_mode(self) -> None:
        """TS-9b: 显式设置 mode。"""
        s = Settings(mode="paper")
        assert s.mode == "paper"

    def test_env_var_mode(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """TS-9c: 环境变量 QS_MODE 覆盖。"""
        monkeypatch.setenv("QS_MODE", "live")
        s = Settings()
        assert s.mode == "live"
