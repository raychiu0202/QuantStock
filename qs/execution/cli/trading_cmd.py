"""CLI 子命令 — 模拟盘 / 实盘交易。

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

import click


def _get_strategy_instance(name: str):
    """获取策略实例。"""
    if name == "ma_cross":
        from qs.strategy.builtin.ma_cross import MACrossStrategy

        return MACrossStrategy()
    elif name == "trend_breakout":
        from qs.strategy.builtin.trend_breakout import TrendBreakoutStrategy

        return TrendBreakoutStrategy()
    elif name == "bollinger_revert":
        from qs.strategy.builtin.bollinger_revert import BollingerRevertStrategy

        return BollingerRevertStrategy()
    elif name == "combined":
        from qs.strategy.builtin.combined import CombinedStrategy

        return CombinedStrategy()
    else:
        raise click.BadParameter(f"未知策略: {name}", param_hint="--strategy")


def register_trading_commands(cli: click.Group) -> None:
    """注册交易相关命令到 CLI group。"""

    @cli.command("paper-trade")
    @click.option(
        "--symbols",
        required=True,
        help="标的列表，逗号分隔（如 600519,000858）",
    )
    @click.option(
        "--strategy",
        "strategy_name",
        default="trend_breakout",
        help="策略名称（默认 trend_breakout）",
    )
    @click.option("--cash", default=100000.0, type=float, help="初始资金（默认 100000）")
    def paper_trade(symbols: str, strategy_name: str, cash: float) -> None:
        """模拟盘交易：用历史数据模拟实时交易。"""
        from qs.execution.environment import Environment, EnvironmentConfig, EnvironmentMode
        from qs.execution.trading_engine import TradingEngine

        sym_list = [s.strip() for s in symbols.split(",")]
        strat = _get_strategy_instance(strategy_name)

        config = EnvironmentConfig(
            mode=EnvironmentMode.PAPER,
            symbols=sym_list,
            initial_cash=cash,
        )
        env = Environment(config)
        engine = TradingEngine(env, strat)

        click.echo(f"模拟盘启动: {symbols}, 策略={strategy_name}, 资金={cash:,.0f}")
        engine.run()
        click.echo("模拟盘运行完毕")

    @cli.command("live-trade")
    @click.option(
        "--symbols",
        required=True,
        help="标的列表，逗号分隔（如 600519,000858）",
    )
    @click.option(
        "--strategy",
        "strategy_name",
        default="trend_breakout",
        help="策略名称（默认 trend_breakout）",
    )
    @click.option("--cash", default=100000.0, type=float, help="初始资金（默认 100000）")
    def live_trade(symbols: str, strategy_name: str, cash: float) -> None:
        """实盘交易（Mock）：验证接口设计，不接入真实券商。"""
        from qs.execution.environment import Environment, EnvironmentConfig, EnvironmentMode
        from qs.execution.trading_engine import TradingEngine

        sym_list = [s.strip() for s in symbols.split(",")]
        strat = _get_strategy_instance(strategy_name)

        config = EnvironmentConfig(
            mode=EnvironmentMode.LIVE,
            symbols=sym_list,
            initial_cash=cash,
        )
        env = Environment(config)
        engine = TradingEngine(env, strat)

        click.echo(f"实盘启动（Mock）: {symbols}, 策略={strategy_name}, 资金={cash:,.0f}")
        engine.run()
        click.echo("实盘运行完毕")
