"""T1.2.3: 全局配置——基于 pydantic-settings。

提供 :class:`Settings` 类，从多个来源加载配置（优先级从高到低）：

1. 代码显式传参（构造时覆盖）
2. 环境变量（``QS_`` 前缀，如 ``QS_DATA_DIR=/tmp/data``）
3. TOML 配置文件（``qs.toml``）
4. 内置默认值

Phase 1 配置项（4 个）：
    - ``data_dir``  数据目录（默认 ``./data``）
    - ``log_dir``   日志目录（默认 ``~/.qs/logs``）
    - ``timezone``  时区（默认 ``Asia/Shanghai``，RULE-009）
    - ``log_level`` 控制台日志级别（默认 ``INFO``）

依赖约束（architecture.md §5）：
    本模块不依赖任何 ``qs.*`` 业务模块。

参考：qs/specs/T1.2.3-spec.md / DEC-029 / DEC-039
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

__all__ = ["Settings"]


class Settings(BaseSettings):
    """全局配置（DEC-029：TOML + 环境变量 + 默认值）。

    使用方式::

        from qs.commons.config import Settings

        settings = Settings()  # 全部默认
        settings = Settings(data_dir=Path("/data"))  # 显式覆盖

    环境变量示例::

        QS_DATA_DIR=/data QS_LOG_LEVEL=DEBUG python -m qs ...

    TOML 配置（项目根目录 ``qs.toml``）::

        data_dir = "/custom/data"
        timezone = "UTC"
    """

    model_config = SettingsConfigDict(
        env_prefix="QS_",
        toml_file="qs.toml",
    )

    data_dir: Path = Field(default=Path("./data"), description="数据存储目录")
    log_dir: Path = Field(default=Path.home() / ".qs" / "logs", description="日志目录")
    timezone: str = Field(default="Asia/Shanghai", description="时区（RULE-009）")
    log_level: str = Field(default="INFO", description="控制台日志级别")
    mode: str = Field(default="backtest", description="运行模式：backtest / paper / live")

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """注册 TOML 配置源（pydantic-settings 2.14 要求显式注册）。"""
        return (
            init_settings,
            env_settings,
            TomlConfigSettingsSource(settings_cls),
        )
