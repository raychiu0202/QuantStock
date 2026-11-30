"""CLI 子命令 — 右侧趋势组合回测。

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import click

# 用户指定的 12 只标的（右侧趋势策略默认池）
DEFAULT_SYMBOLS = (
    "159740",
    "159851",
    "159869",
    "516160",
    "515880",
    "518880",
    "561100",
    "000592",
    "600601",
    "600021",
    "000547",
    "600410",
)


def _fmt_pct(value: float) -> str:
    return f"{value * 100:+.2f}%"


def register_trend_commands(cli: click.Group) -> None:
    """注册右侧趋势组合回测命令。"""

    @cli.command("trend-backtest")
    @click.option("--start", required=True, help="回测起始日（YYYY-MM-DD）")
    @click.option("--end", required=True, help="回测结束日（YYYY-MM-DD）")
    @click.option("--cash", default=100_000.0, type=float, help="初始资金（默认 100000）")
    @click.option("--risk", default=0.005, type=float, help="单笔风险占比（默认 0.005）")
    @click.option("--max-positions", default=5, type=int, help="最大持仓数（默认 5）")
    @click.option("--symbols", default=None, help="标的列表，逗号分隔（默认内置 12 只）")
    @click.option(
        "--data-dir",
        default=None,
        type=click.Path(),
        help="数据目录（默认 data/raw）",
    )
    @click.option("--output", "output_dir", default=None, type=click.Path(), help="结果输出目录")
    def trend_backtest(
        start: str,
        end: str,
        cash: float,
        risk: float,
        max_positions: int,
        symbols: str | None,
        data_dir: str | None,
        output_dir: str | None,
    ) -> None:
        """右侧趋势组合回测（收盘决策、次日开盘执行）。"""
        from qs.backtest.trend_portfolio import (
            TrendBacktestConfig,
            TrendPortfolioBacktester,
        )
        from qs.storage.paths import StoragePath
        from qs.strategy.builtin.trend_follow import TrendConfig

        universe = tuple(s.strip() for s in symbols.split(",")) if symbols else DEFAULT_SYMBOLS
        trend = replace(
            TrendConfig(),
            risk_per_trade=risk,
            max_positions=max_positions,
        )
        cfg = TrendBacktestConfig(
            symbols=universe,
            start=start,
            end=end,
            initial_cash=cash,
            trend=trend,
        )
        bt = TrendPortfolioBacktester(
            cfg,
            data_dir=Path(data_dir) if data_dir else None,
        )
        click.echo(f"回测：{len(universe)} 只标的，{start} ~ {end}，本金 {cash:,.0f}")
        result = bt.run()

        m = result.metrics
        click.echo("\n=== 策略指标 ===")
        click.echo(f"期末权益     : {m['final_equity']:,.0f}")
        click.echo(f"总收益       : {_fmt_pct(m['total_return'])}")
        click.echo(f"年化收益     : {_fmt_pct(m['annual_return'])}")
        click.echo(f"最大回撤     : {_fmt_pct(m['max_drawdown'])}")
        click.echo(f"夏普比率     : {m['sharpe']:.2f}")
        click.echo(f"胜率         : {m['win_rate'] * 100:.1f}%（{int(m['n_sells'])} 笔平仓）")
        click.echo(f"盈亏比       : {m['profit_factor']:.2f}")
        click.echo(f"平均盈利     : {m['avg_win']:,.0f}")
        click.echo(f"平均亏损     : {m['avg_loss']:,.0f}")
        click.echo(f"平均持仓天数 : {m['avg_holding_days']:.0f} 天")
        click.echo(f"平均仓位     : {m['avg_exposure'] * 100:.1f}%")

        click.echo("\n=== 基准对比 ===")
        click.echo(
            f"策略         : {_fmt_pct(m['total_return'])}  回撤 {_fmt_pct(m['max_drawdown'])}"
        )
        labels = {"equal_weight": "12只等权持有", "index": "沪深300(510300)"}
        for key, label in labels.items():
            bm = result.benchmark_metrics.get(key)
            if bm:
                click.echo(
                    f"{label:<12} : {_fmt_pct(bm['total_return'])}  "
                    f"回撤 {_fmt_pct(bm['max_drawdown'])}"
                )

        reports = Path(output_dir) if output_dir else StoragePath().reports_dir
        reports.mkdir(parents=True, exist_ok=True)
        tag = f"trend_{start}_{end}"
        result.equity_curve.to_csv(reports / f"{tag}_equity.csv", index=False)
        result.benchmark_curve.to_csv(reports / f"{tag}_benchmark.csv", index=False)
        if result.trades:
            import pandas as pd

            pd.DataFrame([t.__dict__ for t in result.trades]).to_csv(
                reports / f"{tag}_trades.csv", index=False
            )
        click.echo(f"\n明细已保存 → {reports / tag}_*.csv")
