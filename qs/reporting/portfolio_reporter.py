"""PortfolioReporter — 多品种组合回测 HTML 报告。

在 ChineseReporter 风格基础上，新增组合专属内容：
- 组合级指标卡片（夏普/Sortino/分散化比率）
- 相关性热力图
- 逐品种归因表
- 行业分布饼图

依赖约束（architecture §5）：
    reporting 可依赖 commons + portfolio + storage + execution，不依赖 backtest/broker/strategy。
"""

from __future__ import annotations

import base64
import io
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure

from qs.backtest.types import BacktestResult
from qs.execution.portfolio_evaluator import PortfolioEvaluator
from qs.market.sector import SectorClassifier
from qs.portfolio.attribution import PerformanceAttribution
from qs.portfolio.correlation import CorrelationMatrix

__all__ = ["PortfolioReporter"]

matplotlib.rcParams["font.sans-serif"] = [
    "PingFang HK",
    "PingFang SC",
    "STHeiti",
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
    max-width: 1000px; margin: 0 auto;
}
header { margin-bottom: 2rem; }
header h1 { font-size: 1.5rem; margin-bottom: 0.5rem; }
header p { color: #64748b; font-size: 0.9rem; }
.cards {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: 1rem; margin-bottom: 2rem;
}
.card {
    background: #fff; border-radius: 8px; padding: 1.2rem;
    box-shadow: 0 1px 3px rgba(0,0,0,0.08);
}
.card .label { font-size: 0.85rem; color: #64748b; margin-bottom: 0.3rem; }
.card .value { font-size: 1.5rem; font-weight: 700; }
.card .hint { font-size: 0.78rem; color: #94a3b8; margin-top: 0.3rem; }
.positive { color: #16a34a; }
.negative { color: #dc2626; }
section { margin-bottom: 2rem; }
section h2 {
    font-size: 1.1rem; margin-bottom: 0.8rem;
    padding-bottom: 0.4rem; border-bottom: 1px solid #e2e8f0;
}
section img { width: 100%; border-radius: 6px; margin-bottom: 1rem; }
.explain { font-size: 0.82rem; color: #94a3b8; margin-bottom: 0.5rem; }
table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
th, td { padding: 0.5rem 0.8rem; text-align: left; border-bottom: 1px solid #e2e8f0; }
th { background: #f1f5f9; font-weight: 600; }
.num { text-align: right; font-variant-numeric: tabular-nums; }
.hint-col { color: #94a3b8; font-size: 0.78rem; }
.row-charts {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 1rem;
}
.row-charts img { width: 100%; }
footer {
    text-align: center; color: #94a3b8; font-size: 0.78rem;
    margin-top: 2rem; padding-top: 1rem;
    border-top: 1px solid #e2e8f0;
}
"""


def _fig_to_base64(fig: Figure) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    buf.seek(0)
    b64 = base64.b64encode(buf.read()).decode("ascii")
    plt.close(fig)
    return b64


def _correlation_heatmap(cm: CorrelationMatrix) -> str:
    """生成相关性热力图。"""
    syms = cm.symbols
    n = len(syms)
    table = cm.to_table()
    data = np.array(table)

    fig, ax = plt.subplots(figsize=(max(5, n * 0.8 + 2), max(4, n * 0.8 + 1)))
    im = ax.imshow(data, cmap="RdYlGn", vmin=-1, vmax=1)

    ax.set_xticks(range(n))
    ax.set_yticks(range(n))
    ax.set_xticklabels([str(s) for s in syms], rotation=45, ha="right")
    ax.set_yticklabels([str(s) for s in syms])

    for i in range(n):
        for j in range(n):
            ax.text(j, i, f"{data[i, j]:.2f}", ha="center", va="center", fontsize=8)

    fig.colorbar(im, ax=ax, shrink=0.8, label="相关系数")
    ax.set_title("品种相关性矩阵", fontsize=12)
    return _fig_to_base64(fig)


def _sector_pie(portfolio, classifier: SectorClassifier) -> str:
    """生成行业分布饼图。"""
    sector_map: dict[str, float] = {}
    for sym, pos in portfolio.positions.items():
        if pos.quantity > 0:
            s = classifier.classify(sym)
            sector_map[s] = sector_map.get(s, 0) + pos.market_value

    if not sector_map:
        fig, ax = plt.subplots()
        ax.text(0.5, 0.5, "无持仓", ha="center", va="center")
        return _fig_to_base64(fig)

    labels = list(sector_map.keys())
    values = list(sector_map.values())

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.pie(values, labels=labels, autopct="%1.1f%%", startangle=90)
    ax.set_title("行业分布", fontsize=12)
    return _fig_to_base64(fig)


def _equity_curve_chart(curve) -> str:
    """生成权益曲线图。"""
    if not curve:
        return ""

    dates = [s.timestamp for s in curve]
    equities = [s.total_equity for s in curve]

    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(dates, equities, linewidth=1.5, color="#2563eb")
    ax.fill_between(dates, equities, alpha=0.1, color="#2563eb")
    ax.set_title("组合权益曲线", fontsize=12)
    ax.set_ylabel("权益 (元)")
    ax.grid(True, alpha=0.3)
    fig.autofmt_xdate()
    return _fig_to_base64(fig)


class PortfolioReporter:
    """多品种组合回测 HTML 报告生成器。"""

    def __init__(
        self,
        classifier: SectorClassifier | None = None,
        prices: dict | None = None,
    ) -> None:
        self._classifier = classifier or SectorClassifier()
        self._prices = prices

    def generate(self, result: BacktestResult, output_dir: Path) -> Path:
        """生成完整 HTML 报告。

        Args:
            result: 回测结果。
            output_dir: 输出目录。

        Returns:
            报告文件路径。
        """
        output_dir.mkdir(parents=True, exist_ok=True)

        pf = result.portfolio
        curve = pf.equity_curve
        initial = pf.initial_cash
        final = pf.current_equity

        # 计算指标
        ev = PortfolioEvaluator()
        metrics = ev.evaluate(pf, prices=self._prices)

        # 归因
        attr = PerformanceAttribution(pf)

        # 相关性
        corr_img = ""
        avg_corr = 0.0
        if self._prices and len(self._prices) >= 2:
            cm = CorrelationMatrix(self._prices)
            corr_img = _correlation_heatmap(cm)
            avg_corr = cm.average_correlation()

        # 图表
        equity_img = _equity_curve_chart(curve)
        sector_img = _sector_pie(pf, self._classifier)

        # 构建 HTML
        cls_pos = "positive" if final >= initial else "negative"
        cls_sharpe = "positive" if metrics.sharpe_ratio > 0 else "negative"
        cls_sortino = "positive" if metrics.sortino_ratio > 0 else "negative"

        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>组合回测报告</title>
<style>{_CSS}</style>
</head>
<body>

<header>
<h1>多品种组合回测报告</h1>
<p>品种: {", ".join(str(s) for s in pf.positions if pf.positions[s].quantity > 0) or "无持仓"}
 | 初始资金: {initial:,.0f} | 交易日: {metrics.num_trading_days}天</p>
</header>

<div class="cards">
<div class="card">
  <div class="label">总收益率</div>
  <div class="value {cls_pos}">{metrics.total_return:+.2f}%</div>
  <div class="hint">年化 {metrics.annual_return:+.2f}%</div>
</div>
<div class="card">
  <div class="label">最大回撤</div>
  <div class="value negative">{metrics.max_drawdown:.2%}</div>
  <div class="hint">Calmar {metrics.calmar_ratio:.2f}</div>
</div>
<div class="card">
  <div class="label">夏普比率</div>
  <div class="value {cls_sharpe}">{metrics.sharpe_ratio:.2f}</div>
  <div class="hint">风险调整收益</div>
</div>
<div class="card">
  <div class="label">Sortino</div>
  <div class="value {cls_sortino}">{metrics.sortino_ratio:.2f}</div>
  <div class="hint">只惩罚下行风险</div>
</div>
<div class="card">
  <div class="label">年化波动率</div>
  <div class="value">{metrics.annual_volatility:.2f}%</div>
  <div class="hint">分散化比率 {metrics.diversification_ratio:.2f}</div>
</div>
<div class="card">
  <div class="label">交易笔数</div>
  <div class="value">{len(pf.trades)}</div>
  <div class="hint">平均相关 {avg_corr:.3f}</div>
</div>
</div>

<section>
<h2>权益曲线</h2>
<p class="explain">组合总权益随时间的变化。平稳上升为佳。</p>
<img src="data:image/png;base64,{equity_img}" alt="权益曲线">
</section>

<section>
<h2>行业分布 &amp; 相关性</h2>
<p class="explain">左图：当前持仓行业分布（越分散越好）。右图：品种间涨跌同步程度。</p>
<div class="row-charts">
<img src="data:image/png;base64,{sector_img}" alt="行业分布">
{
            f'<img src="data:image/png;base64,{corr_img}" alt="相关性">'
            if corr_img
            else "<p>品种不足，无法计算相关性</p>"
        }
</div>
</section>

<section>
<h2>逐品种业绩归因</h2>
<p class="explain">每个品种对组合收益的贡献。正值表示赚钱，负值表示亏钱。</p>
<table>
<tr>
  <th>品种</th><th>行业</th><th>收益贡献</th><th>收益率</th>
  <th>已实现</th><th>未实现</th><th>交易笔数</th><th>权重</th>
</tr>
{self._attribution_rows(attr)}
</table>
</section>

{self._top_performer_section(attr)}

{self._trades_section(pf.trades)}

<footer>
<p>报告生成时间: {result.run_timestamp.strftime("%Y-%m-%d %H:%M:%S")} | qs 组合回测系统</p>
</footer>

</body>
</html>"""

        report_path = output_dir / "portfolio_report.html"
        report_path.write_text(html, encoding="utf-8")
        return report_path

    def _attribution_rows(self, attr: PerformanceAttribution) -> str:
        rows = []
        for sym, report in attr.by_symbol.items():
            sector = self._classifier.classify(sym)
            cls = "positive" if report.total_pnl >= 0 else "negative"
            rows.append(
                f"<tr>"
                f"<td>{sym}</td>"
                f"<td>{sector}</td>"
                f'<td class="num {cls}">{report.total_pnl:+,.0f}</td>'
                f'<td class="num {cls}">{report.return_contribution:+.2%}</td>'
                f'<td class="num">{report.realized_pnl:+,.0f}</td>'
                f'<td class="num">{report.unrealized_pnl:+,.0f}</td>'
                f'<td class="num">{report.num_trades}</td>'
                f'<td class="num">{report.weight_contribution:.1%}</td>'
                f"</tr>"
            )
        return "\n".join(rows)

    def _top_performer_section(self, attr: PerformanceAttribution) -> str:
        best = attr.top_performer
        worst = attr.worst_performer
        if not best or not worst:
            return ""

        return f"""
<section>
<h2>最佳 &amp; 最差</h2>
<div class="cards">
<div class="card">
  <div class="label">最佳贡献</div>
  <div class="value positive">{best.symbol} {best.total_pnl:+,.0f}</div>
  <div class="hint">{self._classifier.classify(best.symbol)}</div>
</div>
<div class="card">
  <div class="label">最大拖累</div>
  <div class="value negative">{worst.symbol} {worst.total_pnl:+,.0f}</div>
  <div class="hint">{self._classifier.classify(worst.symbol)}</div>
</div>
</div>
</section>"""

    def _trades_section(self, trades) -> str:
        if not trades:
            return "<section><h2>交易记录</h2><p>无交易</p></section>"

        rows = []
        for t in trades[:30]:  # 最多显示 30 笔
            cls = "positive" if t.side == "buy" else "negative"
            rows.append(
                f"<tr>"
                f"<td>{t.timestamp.strftime('%Y-%m-%d')}</td>"
                f'<td class="{cls}">{t.side}</td>'
                f"<td>{t.symbol}</td>"
                f'<td class="num">{t.quantity}</td>'
                f'<td class="num">{t.price:.2f}</td>'
                f'<td class="num">{t.price * t.quantity:,.0f}</td>'
                f"</tr>"
            )

        extra = (
            f'<p class="hint-col">仅显示前30笔，共 {len(trades)} 笔</p>' if len(trades) > 30 else ""
        )

        return f"""
<section>
<h2>交易记录</h2>
<table>
<tr><th>日期</th><th>方向</th><th>品种</th><th>数量</th><th>价格</th><th>金额</th></tr>
{"".join(rows)}
</table>
{extra}
</section>"""
