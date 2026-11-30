"""CLI 子命令 — 实战信号服务。

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

import json
from pathlib import Path

import click

_ACTION_CN = {
    "entry": "建仓买入",
    "add": "加仓",
    "reduce": "减仓",
    "exit": "清仓卖出",
    "hold": "持有",
    "none": "观望",
}


def register_signal_commands(cli: click.Group) -> None:
    """注册信号相关命令到 CLI group。"""

    @cli.group("signal")
    def signal() -> None:
        """实战信号：每日操作建议。"""

    @signal.command("daily")
    def signal_daily() -> None:
        """生成今日右侧趋势操作建议。"""
        from qs.signal.service import SignalService

        click.echo("正在分析...")
        svc = SignalService()
        report = svc.daily()

        regime_cn = {"bullish": "牛市", "bearish": "熊市", "ranging": "震荡"}
        icons = {"bullish": "↑", "bearish": "↓", "ranging": "→"}
        regime_name = regime_cn.get(report.market_regime, report.market_regime)
        icon = icons.get(report.market_regime, "?")

        click.echo(f"\n右侧趋势信号 — {report.date}（价格数据截至 {report.data_date}）")
        click.echo(f"\n大盘状态: {icon} {regime_name}")
        click.echo(f"总仓位上限: {report.position_cap:.0%}   本金: {report.capital:,.0f}")

        def _label(symbol: str, name: str) -> str:
            return f"{name}({symbol})" if name else symbol

        actionable = [a for a in report.actions if a.action not in ("none", "hold")]
        if actionable:
            click.echo("\n今日操作:")
            for a in actionable:
                click.echo(
                    f"  {_label(a.symbol, a.name)}  参考价 {a.price:.2f}  止损 {a.stop_price:.2f}"
                )
                click.echo(f"  → {_ACTION_CN[a.action]} {a.quantity} 股；{a.reason}")

        holds = [a for a in report.actions if a.action == "hold"]
        if holds:
            click.echo("\n持有中（无需操作）:")
            for a in holds:
                click.echo(
                    f"  {_label(a.symbol, a.name)}  参考价 {a.price:.2f}  "
                    f"止损 {a.stop_price:.2f}  {a.reason}"
                )

        waits = [a for a in report.actions if a.action == "none"]
        if waits:
            click.echo(f"\n观望 {len(waits)} 只：")
            for a in waits:
                click.echo(f"  {_label(a.symbol, a.name)}  {a.reason}")

        if not actionable:
            click.echo("\n今日无买卖操作。")

        signal_path = Path("data/signals") / f"{report.date}.json"
        click.echo(f"\n信号已保存到: {signal_path}")

    @signal.command("add")
    @click.option("--symbol", required=True, help="标的代码")
    @click.option("--price", required=True, type=float, help="买入价格")
    @click.option("--quantity", required=True, type=int, help="数量（股）")
    @click.option("--date", "entry_date", default=None, help="买入日期（YYYY-MM-DD，默认今天）")
    def signal_add(symbol: str, price: float, quantity: int, entry_date: str | None) -> None:
        """添加持仓。"""
        from datetime import date as date_type

        from qs.signal.portfolio import PortfolioManager

        d = entry_date or date_type.today().isoformat()
        mgr = PortfolioManager()
        mgr.add(symbol, price, quantity, d)
        click.echo(f"已添加: {symbol} 价格={price} 数量={quantity} 日期={d}")

    @signal.command("remove")
    @click.option("--symbol", required=True, help="标的代码")
    def signal_remove(symbol: str) -> None:
        """移除持仓。"""
        from qs.signal.portfolio import PortfolioManager

        mgr = PortfolioManager()
        if mgr.remove(symbol):
            click.echo(f"已移除: {symbol}")
        else:
            click.echo(f"未找到: {symbol}")

    @signal.command("portfolio")
    def signal_portfolio() -> None:
        """查看当前持仓。"""
        from qs.market.names import get_name
        from qs.signal.portfolio import PortfolioManager

        mgr = PortfolioManager()
        holdings = mgr.load()

        if not holdings:
            click.echo("当前无持仓。")
            return

        click.echo(f"{'标的':<20} {'买入价':>8} {'数量':>6} {'买入日期':<12} {'止损线':>8}")
        click.echo("-" * 62)
        for h in holdings:
            name = get_name(h.symbol)
            label = f"{name}({h.symbol})" if name else h.symbol
            click.echo(
                f"{label:<20} {h.entry_price:>8.2f} {h.quantity:>6} "
                f"{h.entry_date:<12} {h.stop_price:>8.2f}"
            )

    @signal.command("history")
    @click.option("--days", default=7, type=int, help="查看最近 N 天的信号（默认 7）")
    def signal_history(days: int) -> None:
        """查看历史信号。"""
        import datetime

        signal_dir = Path("data/signals")
        if not signal_dir.exists():
            click.echo("无历史信号。")
            return

        found = False
        for i in range(days):
            d = (datetime.date.today() - datetime.timedelta(days=i)).isoformat()
            path = signal_dir / f"{d}.json"
            if path.exists():
                found = True
                data = json.loads(path.read_text(encoding="utf-8"))
                regime_cn = {"bullish": "牛市", "bearish": "熊市", "ranging": "震荡"}
                regime = regime_cn.get(data.get("market_regime", ""), "")
                actions = data.get("actions", [])
                n_buy = sum(1 for a in actions if a.get("action") in ("entry", "add"))
                n_sell = sum(1 for a in actions if a.get("action") in ("reduce", "exit"))
                n_hold = sum(1 for a in actions if a.get("action") == "hold")
                cap = data.get("position_cap", data.get("suggested_position_pct", 0))
                click.echo(
                    f"{d}  {regime}  仓位上限 {cap:.0%}  买入 {n_buy}  卖出 {n_sell}  持有 {n_hold}"
                )

        if not found:
            click.echo(f"最近 {days} 天无信号记录。")
