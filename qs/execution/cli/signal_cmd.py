"""CLI 子命令 — 实战信号服务。

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

import json
from pathlib import Path

import click


def register_signal_commands(cli: click.Group) -> None:
    """注册信号相关命令到 CLI group。"""

    @cli.group("signal")
    def signal() -> None:
        """实战信号：每日操作建议。"""

    @signal.command("daily")
    def signal_daily() -> None:
        """生成今日实战信号报告。"""
        from qs.signal.service import SignalService

        click.echo("正在分析...")
        svc = SignalService()
        report = svc.daily()

        # 终端输出
        regime_cn = {"bullish": "牛市", "bearish": "熊市", "ranging": "震荡"}
        icons = {"bullish": "↑", "bearish": "↓", "ranging": "→"}
        regime_name = regime_cn.get(report.market_regime, report.market_regime)
        icon = icons.get(report.market_regime, "?")

        click.echo(f"\n实战信号 — {report.date}")
        click.echo(f"\n大盘状态: {icon} {regime_name}")
        click.echo(f"建议仓位: {report.suggested_position_pct:.0%}")

        # 卖出信号
        if report.sell_signals:
            click.echo("\n卖出信号:")
            for ss in report.sell_signals:
                pnl = f"{ss.pnl_pct:+.1%}"
                click.echo(f"  {ss.symbol} {ss.name}  {ss.reason}  盈亏 {pnl}")
                click.echo(f"  → 建议：卖出 {ss.quantity} 股")

        # 买入信号
        if report.buy_signals:
            click.echo("\n买入信号:")
            for bs in report.buy_signals:
                click.echo(
                    f"  {bs.symbol} {bs.name}  {bs.reason}  "
                    f"建议价 {bs.suggested_price:.2f}  止损 {bs.stop_loss_price:.2f}"
                )
                click.echo(
                    f"  → 建议：买入 {bs.suggested_quantity} 股（仓位 {bs.position_pct:.0%}）"
                )

        # 持仓监控
        if report.holdings_status:
            click.echo("\n持仓监控:")
            status_icons = {"safe": "✅", "warning": "⚠️", "danger": "🔴"}
            for h in report.holdings_status:
                si = status_icons.get(h.status, "?")
                pnl = f"{h.pnl_pct:+.1%}"
                click.echo(
                    f"  {h.symbol} {h.name}  盈亏 {pnl}  "
                    f"止损线 {h.stop_loss_price:.2f}  当前 {h.current_price:.2f}  {si}"
                )

        if not report.buy_signals and not report.sell_signals and not report.holdings_status:
            click.echo("\n无信号（无持仓，且 ML 选股无数据或无模型）。")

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
        from qs.signal.portfolio import PortfolioManager

        mgr = PortfolioManager()
        holdings = mgr.load()

        if not holdings:
            click.echo("当前无持仓。")
            return

        click.echo(f"{'代码':<8} {'买入价':>8} {'数量':>6} {'买入日期':<12}")
        click.echo("-" * 40)
        for h in holdings:
            click.echo(f"{h.symbol:<8} {h.entry_price:>8.2f} {h.quantity:>6} {h.entry_date:<12}")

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
                n_buy = len(data.get("buy_signals", []))
                n_sell = len(data.get("sell_signals", []))
                n_hold = len(data.get("holdings_status", []))
                click.echo(
                    f"{d}  {regime}  仓位 {data.get('suggested_position_pct', 0):.0%}  "
                    f"买入 {n_buy}  卖出 {n_sell}  持仓 {n_hold}"
                )

        if not found:
            click.echo(f"最近 {days} 天无信号记录。")
