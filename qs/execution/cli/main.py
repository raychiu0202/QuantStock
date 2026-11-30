"""CLI 入口 — 注册所有子命令。

使用 click 构建，入口定义在 pyproject.toml [project.scripts]。

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

import click

from qs.execution.cli.backtest_cmd import register_backtest_commands
from qs.execution.cli.download_cmd import register_download_commands
from qs.execution.cli.factor_cmd import factor
from qs.execution.cli.market_cmd import register_market_commands
from qs.execution.cli.ml_cmd import ml
from qs.execution.cli.portfolio_cmd import register_portfolio_commands
from qs.execution.cli.signal_cmd import register_signal_commands
from qs.execution.cli.trading_cmd import register_trading_commands
from qs.execution.cli.trend_cmd import register_trend_commands

__all__ = ["cli"]


@click.group()
@click.version_option(package_name="qs")
def cli() -> None:
    """qs — A 股量化回测系统。"""


# 注册子命令
cli.add_command(factor)
cli.add_command(ml)
register_download_commands(cli)
register_backtest_commands(cli)
register_portfolio_commands(cli)
register_trading_commands(cli)
register_market_commands(cli)
register_signal_commands(cli)
register_trend_commands(cli)
