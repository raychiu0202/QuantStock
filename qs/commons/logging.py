"""T1.2.2: 日志工厂——基于 loguru 的统一日志服务。

提供 :func:`get_logger` 工厂函数，返回配置好的 loguru Logger 实例：

- **控制台**（stderr）：INFO 及以上，彩色格式，含模块名 ``[{name}]``
- **文件**：DEBUG 及以上，按日轮转，保留 30 天，UTF-8 编码
- 默认路径：``~/.qs/logs/{name}.log``（跨平台，architecture §10）

为什么包装而不直接用 loguru：
    loguru 默认 logger 是全局单例，多模块共享同一配置。包装后每个模块
    （market / strategy / backtest ...）拥有独立日志文件，便于排错。
    同时避免污染其他库的日志（CON-9）。

规则：
    - DEC-030：同时输出控制台（INFO+）和文件（DEBUG+），按日轮转
    - DEC-038：loguru >= 0.7

依赖约束（architecture.md §5）：
    本模块不依赖任何 ``qs.*`` 业务模块。

参考：qs/specs/T1.2.2-spec.md
"""

from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger

__all__ = ["get_logger"]

# 默认日志目录（architecture §10：跨平台，用 Path.home()）
_DEFAULT_LOG_DIR = Path.home() / ".qs" / "logs"

# 日志格式（控制台 vs 文件共享同一基础格式）
_CONSOLE_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>[{extra[name]}]</cyan> | "
    "<level>{message}</level>"
)

_FILE_FORMAT = "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | [{extra[name]}] | {message}"


def get_logger(name: str, *, log_dir: Path | None = None):
    """日志工厂：返回配置好的独立 loguru Logger。

    每次调用创建一个新的 logger 副本（通过 ``logger.bind()``），
    配置独立的控制台 sink 和文件 sink，互不干扰。

    Args:
        name:    模块标识（如 ``"market"``、``"backtest"``），
                 用于日志文件名 ``{name}.log`` 和日志格式中的标签。
        log_dir: 日志目录覆盖。``None`` 时使用默认 ``~/.qs/logs/``。

    Returns:
        配置好两个 sink 的 loguru Logger 实例。
    """
    target_dir = log_dir if log_dir is not None else _DEFAULT_LOG_DIR

    # 创建独立子 logger（bind 返回带 extra 的代理，不污染全局）
    new_logger = logger.bind(name=name)

    # 添加控制台 sink（stderr，INFO+，彩色）
    new_logger.add(
        sys.stderr,
        level="INFO",
        format=_CONSOLE_FORMAT,
        colorize=True,
        filter=lambda record: record["extra"].get("name") == name,
    )

    # 添加文件 sink（DEBUG+，按日轮转，保留 30 天）
    # 日志目录不可写时 fallback 到仅 stderr 输出
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        log_file = target_dir / f"{name}.log"
        # 测试写入权限
        log_file.open("a").close()
        new_logger.add(
            str(log_file),
            level="DEBUG",
            format=_FILE_FORMAT,
            rotation="00:00",
            retention="30 days",
            encoding="utf-8",
            filter=lambda record: record["extra"].get("name") == name,
        )
    except OSError:
        pass  # 日志目录不可写，仅使用 stderr

    return new_logger
