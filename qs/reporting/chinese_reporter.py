"""中文 HTML 回测报告 — 纯中文 + 大白话解释，替代 QuantStats。

每个核心指标附带通俗易懂的中文解释，让非金融背景的用户也能看懂。
图表用 matplotlib 生成 base64 内嵌，单文件自包含，离线可用。

依赖约束（architecture §5）：
    reporting 可依赖 commons + portfolio + storage，不依赖其他业务模块。
"""

from __future__ import annotations

import base64
import io
from math import sqrt
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure

from qs.backtest.types import BacktestResult
from qs.portfolio.trade import Trade
from qs.reporting.reporter import CsvReporter, Reporter

__all__ = ["ChineseReporter"]

# matplotlib 中文字体（macOS: PingFang, Windows: SimHei, Linux: WenQuanYi）
matplotlib.rcParams["font.sans-serif"] = [
    "PingFang HK",
    "PingFang SC",
    "STHeiti",
    "Heiti TC",
    "SimHei",
    "WenQuanYi Micro Hei",
    "sans-serif",
]
matplotlib.rcParams["axes.unicode_minus"] = False

_CSS = """\
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
    font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
    background: #f8fafc; color: #1e293b; padding: 2rem;
    max-width: 900px; margin: 0 auto;
}
header { margin-bottom: 2rem; }
header h1 { font-size: 1.5rem; margin-bottom: 0.5rem; }
header p { color: #64748b; font-size: 0.9rem; }
.cards {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 1rem; margin-bottom: 2rem;
}
.card {
    background: #fff; border-radius: 8px; padding: 1.2rem;
    box-shadow: 0 1px 3px rgba(0,0,0,0.08);
}
.card .label { font-size: 0.85rem; color: #64748b; margin-bottom: 0.3rem; }
.card .value { font-size: 1.6rem; font-weight: 700; }
.card .hint { font-size: 0.78rem; color: #94a3b8; margin-top: 0.3rem; }
.positive { color: #16a34a; }
.negative { color: #dc2626; }
.risk-notice {
    background: #fef3c7; border: 1px solid #f59e0b;
    border-radius: 8px; padding: 1rem;
    margin-bottom: 1.5rem; font-size: 0.9rem;
}
.diag-box {
    background: #fff; border-radius: 8px; padding: 1.2rem;
    margin-bottom: 1.5rem;
    border-left: 4px solid #f59e0b;
    box-shadow: 0 1px 3px rgba(0,0,0,0.08);
}
.diag-box.hard { border-left-color: #dc2626; }
.diag-box h3 { font-size: 0.95rem; margin-bottom: 0.6rem; }
.diag-item {
    font-size: 0.85rem; margin-bottom: 0.5rem;
    padding: 0.4rem 0; border-bottom: 1px solid #f1f5f9;
}
.diag-item:last-child { border-bottom: none; }
.diag-item .code {
    font-weight: 600; font-size: 0.8rem;
    padding: 1px 6px; border-radius: 3px; margin-right: 0.4rem;
}
.diag-item .code.hard-code { background: #fecaca; color: #991b1b; }
.diag-item .code.soft-code { background: #fef3c7; color: #92400e; }
.diag-item .detail { color: #64748b; font-size: 0.8rem; margin-top: 0.15rem; }
section { margin-bottom: 2rem; }
section h2 {
    font-size: 1.1rem; margin-bottom: 0.8rem;
    padding-bottom: 0.4rem; border-bottom: 1px solid #e2e8f0;
}
section img { width: 100%; border-radius: 6px; }
.explain { font-size: 0.82rem; color: #94a3b8; margin-bottom: 0.5rem; }
table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
th, td { padding: 0.5rem 0.8rem; text-align: left; border-bottom: 1px solid #e2e8f0; }
th { background: #f1f5f9; font-weight: 600; }
.hint-col { color: #94a3b8; font-size: 0.78rem; }
footer {
    text-align: center; color: #94a3b8; font-size: 0.78rem;
    margin-top: 2rem; padding-top: 1rem;
    border-top: 1px solid #e2e8f0;
}
"""


def _fig_to_base64(fig: Figure) -> str:
    """将 matplotlib Figure 转为 base64 PNG 字符串。"""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    buf.seek(0)
    b64 = base64.b64encode(buf.read()).decode("ascii")
    plt.close(fig)
    return b64


def _compute_metrics(result: BacktestResult) -> dict[str, object]:
    """计算全部报告指标。"""
    pf = result.portfolio
    curve = pf.equity_curve
    trades = pf.trades
    initial = pf.initial_cash
    final = pf.current_equity

    # 基础指标
    total_pnl = final - initial
    total_return_pct = (total_pnl / initial) * 100 if initial else 0.0
    trading_days = len(curve)

    # 年化收益
    ann_return = 0.0
    if trading_days > 1 and initial > 0:
        ann_return = ((final / initial) ** (244 / trading_days) - 1) * 100

    # 日收益率序列 → 波动率 + 夏普
    daily_returns: list[float] = []
    if len(curve) > 1:
        for i in range(1, len(curve)):
            prev_eq = curve[i - 1].total_equity
            if prev_eq > 0:
                daily_returns.append((curve[i].total_equity / prev_eq) - 1)

    ann_vol = 0.0
    sharpe = 0.0
    if daily_returns:
        arr = np.array(daily_returns)
        std = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
        ann_vol = std * sqrt(244) * 100
        if ann_vol > 0:
            sharpe = (ann_return - 3.0) / ann_vol  # 无风险利率 ≈ 3%

    # 回撤序列（从 equity curve 计算，上限 100%）
    max_dd_pct = 0.0
    max_dd_days = 0
    if curve:
        peak = curve[0].total_equity
        dd_start_idx = 0
        for i, snap in enumerate(curve):
            if snap.total_equity > peak:
                peak = snap.total_equity
                dd_start_idx = i
            dd = min((peak - snap.total_equity) / peak * 100, 100.0) if peak > 0 else 0.0
            if dd > max_dd_pct:
                max_dd_pct = dd
                max_dd_days = i - dd_start_idx

    # 交易配对（买入→卖出）
    buys: list[Trade] = []
    round_trips: list[tuple[Trade, Trade]] = []
    for t in trades:
        if t.side == "buy":
            buys.append(t)
        elif t.side == "sell" and buys:
            round_trips.append((buys.pop(0), t))

    wins = sum(1 for b, s in round_trips if s.price * s.quantity > b.price * b.quantity)
    win_rate = (wins / len(round_trips) * 100) if round_trips else 0.0

    # 盈亏比
    profit_sum = 0.0
    loss_sum = 0.0
    for b, s in round_trips:
        pnl = (s.price - b.price) * min(b.quantity, s.quantity)
        if pnl > 0:
            profit_sum += pnl
        else:
            loss_sum += abs(pnl)
    if loss_sum > 0:
        profit_factor: float = profit_sum / loss_sum
    elif profit_sum > 0:
        profit_factor = float("inf")
    else:
        profit_factor = 0.0

    # 单笔最大盈亏
    trade_pnls = [(s.price - b.price) * min(b.quantity, s.quantity) for b, s in round_trips]
    max_win = max(trade_pnls) if trade_pnls else 0.0
    max_loss = min(trade_pnls) if trade_pnls else 0.0

    # 平均持仓天数
    avg_hold = 0.0
    if round_trips:
        hold_days = [(s.timestamp - b.timestamp).days for b, s in round_trips]
        avg_hold = sum(hold_days) / len(hold_days)

    # 总手续费
    total_commission = sum(t.commission + t.stamp_duty for t in trades)

    # 日期范围
    start_str = str(result.config.start_date) if result.config.start_date else ""
    end_str = str(result.config.end_date) if result.config.end_date else ""

    pnl_verb = "赚" if total_pnl >= 0 else "亏"
    ann_verb = "赚" if ann_return >= 0 else "亏"

    return {
        "initial_cash": initial,
        "final_equity": final,
        "total_pnl": total_pnl,
        "total_return_pct": total_return_pct,
        "ann_return_pct": ann_return,
        "ann_vol_pct": ann_vol,
        "sharpe": sharpe,
        "max_dd_pct": max_dd_pct,
        "max_dd_days": max_dd_days,
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "total_trades": len(trades),
        "round_trips": len(round_trips),
        "wins": wins,
        "max_win": max_win,
        "max_loss": max_loss,
        "avg_hold": avg_hold,
        "total_commission": total_commission,
        "trading_days": trading_days,
        "stopped_by_risk": result.stopped_by_risk,
        "symbol": str(result.config.symbol),
        "start_date": start_str,
        "end_date": end_str,
        "run_timestamp": result.run_timestamp.strftime("%Y-%m-%d %H:%M:%S"),
        "pnl_cls": "positive" if total_pnl >= 0 else "negative",
        "pnl_sign": "+" if total_pnl >= 0 else "",
        "pnl_verb": pnl_verb,
        "ann_verb": ann_verb,
    }


def _generate_charts(result: BacktestResult) -> dict[str, str]:
    """生成图表并返回 base64 字典。"""
    import warnings

    curve = result.portfolio.equity_curve
    charts: dict[str, str] = {}

    if not curve:
        return charts

    dates = [s.timestamp for s in curve]
    equities = [s.total_equity for s in curve]

    # 1. 资金曲线（抑制字体缺失警告）
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fig1, ax1 = plt.subplots(figsize=(10, 4))
        ax1.fill_between(dates, equities, alpha=0.15, color="#2563eb")  # type: ignore[arg-type]
        ax1.plot(dates, equities, color="#2563eb", linewidth=1.5)  # type: ignore[arg-type]
        ax1.set_title("Equity Curve")
        ax1.set_ylabel("Equity")
        ax1.grid(True, alpha=0.3)
        fig1.autofmt_xdate()
        charts["equity"] = _fig_to_base64(fig1)

    # 2. 回撤图
    peaks = np.maximum.accumulate(equities)
    drawdowns = (peaks - np.array(equities)) / peaks * 100

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fig2, ax2 = plt.subplots(figsize=(10, 3))
        ax2.fill_between(dates, drawdowns, alpha=0.3, color="#dc2626")  # type: ignore[arg-type]
        ax2.plot(dates, drawdowns, color="#dc2626", linewidth=1)  # type: ignore[arg-type]
        ax2.set_title("Drawdown")
        ax2.set_ylabel("Drawdown (%)")
        ax2.invert_yaxis()
        ax2.grid(True, alpha=0.3)
        fig2.autofmt_xdate()
        charts["drawdown"] = _fig_to_base64(fig2)

    return charts


def _metric_row(label: str, value: str, hint: str, cls: str = "") -> str:
    """生成一行指标 HTML。"""
    cls_attr = f' class="{cls}"' if cls else ""
    hint_cls = ' class="hint-col"'
    return f"<tr><td>{label}</td><td{cls_attr}>{value}</td><td{hint_cls}>{hint}</td></tr>"


def _render_html(
    result: BacktestResult,
    m: dict[str, object],
    charts: dict[str, str],
) -> str:
    """拼装完整 HTML。"""
    # 交易记录行
    trade_rows = ""
    for t in result.portfolio.trades:
        side_text = "买入" if t.side == "buy" else "卖出"
        side_color = "#16a34a" if t.side == "buy" else "#dc2626"
        fee = t.commission + t.stamp_duty
        trade_rows += (
            f"<tr>"
            f"<td>{t.timestamp.strftime('%Y-%m-%d')}</td>"
            f'<td style="color:{side_color}">{side_text}</td>'
            f"<td>{t.price:.4f}</td>"
            f"<td>{t.quantity}</td>"
            f"<td>{fee:.2f}</td></tr>\n"
        )

    risk_notice = ""
    if m["stopped_by_risk"]:
        risk_notice = (
            '<div class="risk-notice">⚠ 本回测因触发风控规则（亏损超限）而提前终止。</div>'
        )

    # 诊断区块
    diag_html = ""
    if result.warnings:
        has_hard = any("[HARD]" in w for w in result.warnings)
        box_cls = "hard" if has_hard else ""
        title = "诊断结果" if not has_hard else "诊断结果（含系统异常）"
        items = ""
        for w in result.warnings:
            is_hard = "[HARD]" in w
            code_cls = "hard-code" if is_hard else "soft-code"
            # 解析: "[HARD/SOFT] CODE: message — detail"
            parts = w.split(": ", 1)
            code = parts[0].split("] ")[1] if len(parts) > 1 else "?"
            rest = parts[1] if len(parts) > 1 else w
            msg_detail = rest.split(" — ", 1)
            msg = msg_detail[0]
            detail = msg_detail[1] if len(msg_detail) > 1 else ""
            items += (
                f'<div class="diag-item">'
                f'<span class="code {code_cls}">{code}</span>'
                f" {msg}"
                f'<div class="detail">{detail}</div>'
                f"</div>"
            )
        diag_html = (
            f'<div class="diag-box {box_cls}">'
            f"<h3>⚠ {title}：{len(result.warnings)} 个问题</h3>"
            f"{items}</div>"
        )

    pf_val = m["profit_factor"]
    pf_text = f"{pf_val:.2f}" if isinstance(pf_val, float) and pf_val != float("inf") else "∞"

    pnl_abs = abs(float(m["total_pnl"]))  # type: ignore[arg-type]

    rows = [
        _metric_row("最终资产", f"{m['final_equity']:,.2f} 元", "回测结束时账户余额"),
        _metric_row(
            "总盈亏",
            f"{m['pnl_sign']}{m['total_pnl']:,.2f} 元",
            f"一共{m['pnl_verb']}的钱",
            str(m["pnl_cls"]),
        ),
        _metric_row(
            "年化收益率",
            f"{m['ann_return_pct']:.2f}%",
            f"按年算，平均每年{m['ann_verb']}这么多",
        ),
        _metric_row(
            "年化波动率",
            f"{m['ann_vol_pct']:.2f}%",
            "每天收益上下波动有多大；数字越大越不稳",
        ),
        _metric_row(
            "夏普比率",
            f"{m['sharpe']:.2f}",
            "每承担一份风险换来多少收益；大于 1 就不错",
        ),
        _metric_row(
            "最大回撤持续",
            f"{m['max_dd_days']} 天",
            "从亏到回本，最长熬了这么久",
        ),
        _metric_row(
            "盈亏比",
            pf_text,
            "赚的钱总和 ÷ 亏的钱总和；大于 1 说明整体赚钱",
        ),
        _metric_row(
            "单笔最大盈利",
            f"+{m['max_win']:,.2f} 元",
            "最赚钱的一笔交易",
            "positive",
        ),
        _metric_row(
            "单笔最大亏损",
            f"{m['max_loss']:,.2f} 元",
            "最亏的一笔交易",
            "negative",
        ),
        _metric_row(
            "平均持仓",
            f"{m['avg_hold']:.1f} 天",
            "平均每次买卖之间隔了几天",
        ),
        _metric_row(
            "总手续费",
            f"{m['total_commission']:,.2f} 元",
            "一共交了这么多给券商和交易所",
        ),
    ]
    metrics_table = "\n".join(rows)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>回测报告 — {m["symbol"]}</title>
<style>
{_CSS}
</style>
</head>
<body>

<header>
<h1>回测报告 — {m["symbol"]}</h1>
<p>回测区间：{m["start_date"]} ~ {m["end_date"]}
 | 初始资金：{m["initial_cash"]:,.0f} 元
 | 交易日：{m["trading_days"]} 天</p>
<p>生成时间：{m["run_timestamp"]}</p>
</header>

{risk_notice}

{diag_html}

<section class="cards">
<div class="card">
    <div class="label">总收益率</div>
    <div class="value {m["pnl_cls"]}">{m["pnl_sign"]}{m["total_return_pct"]:.2f}%</div>
    <div class="hint">相比投入的钱，{m["pnl_verb"]}了 {pnl_abs:,.2f} 元</div>
</div>
<div class="card">
    <div class="label">最大回撤</div>
    <div class="value negative">-{m["max_dd_pct"]:.2f}%</div>
    <div class="hint">从最高点算起，最多一次跌了 {m["max_dd_pct"]:.2f}%</div>
</div>
<div class="card">
    <div class="label">胜率</div>
    <div class="value">{m["win_rate"]:.1f}%</div>
    <div class="hint">{m["wins"]} 笔盈利 / 共 {m["round_trips"]} 笔交易</div>
</div>
<div class="card">
    <div class="label">总交易数</div>
    <div class="value">{m["total_trades"]}</div>
    <div class="hint">含买入和卖出</div>
</div>
</section>

<section>
<h2>资金曲线</h2>
<p class="explain">
这条线展示你的账户总资产随时间的变化。
线往上走就是赚钱，往下走就是亏钱。</p>
<img src="data:image/png;base64,{charts.get("equity", "")}" alt="资金曲线" />
</section>

<section>
<h2>回撤分析</h2>
<p class="explain">
回撤就是从资产最高点跌下来多少。
这个图展示"最惨的时候"跌了多少。</p>
<img src="data:image/png;base64,{charts.get("drawdown", "")}" alt="回撤" />
</section>

<section>
<h2>详细指标</h2>
<table>
<tr><th>指标</th><th>数值</th><th>说明</th></tr>
{metrics_table}
</table>
</section>

<section>
<h2>交易记录</h2>
<table>
<tr><th>日期</th><th>方向</th><th>价格</th><th>数量</th><th>手续费</th></tr>
{trade_rows}
</table>
</section>

<footer>
<p>qs 回测系统 | 本报告仅供参考，不构成投资建议</p>
</footer>

</body>
</html>"""


class ChineseReporter(Reporter):
    """中文 HTML 回测报告（纯中文 + 大白话解释）。

    使用方式::

        reporter = ChineseReporter()
        reporter.generate(result, Path("output/"))
        # 产出: output/trades.csv, output/equity.csv, output/report.html
    """

    def __init__(self, csv_reporter: CsvReporter | None = None) -> None:
        self._csv = csv_reporter or CsvReporter()

    def generate(self, result: BacktestResult, output_dir: Path) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)

        # 先输出 CSV
        self._csv.generate(result, output_dir)

        # 计算指标
        metrics = _compute_metrics(result)

        # 生成图表
        charts = _generate_charts(result)

        # 渲染 HTML
        html = _render_html(result, metrics, charts)
        (output_dir / "report.html").write_text(html, encoding="utf-8")

        return output_dir
