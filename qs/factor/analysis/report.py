"""因子分析报告——中文 HTML 报告生成。

将 IC 分析 + 分层分析 + 相关性分析结果汇总为一份可读的 HTML 报告。

依赖约束：仅依赖 qs.factor.analysis + pandas/numpy，不引入额外第三方库。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from qs.factor.analysis.correlation import RedundantPair
from qs.factor.analysis.ic import ICSeries
from qs.factor.analysis.quantile import QuantileResult

__all__ = ["FactorAnalysisReporter"]


class FactorAnalysisReporter:
    """因子分析报告生成器。"""

    def generate_html(
        self,
        ic_summaries: list[ICSeries],
        quantile_results: list[QuantileResult],
        redundant_pairs: list[RedundantPair],
        output_path: Path,
    ) -> Path:
        """生成 HTML 分析报告。

        Args:
            ic_summaries:      IC 分析结果列表。
            quantile_results:  分层分析结果列表。
            redundant_pairs:   冗余因子对列表。
            output_path:       输出文件路径。

        Returns:
            报告文件路径。
        """
        sections: list[str] = []
        sections.append(_html_header())
        sections.append(_html_ic_table(ic_summaries))
        sections.append(_html_quantile_table(quantile_results))
        sections.append(_html_redundant(redundant_pairs))
        sections.append(_html_footer())

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("\n".join(sections), encoding="utf-8")
        return output_path

    def generate_text(
        self,
        ic_summaries: list[ICSeries],
        quantile_results: list[QuantileResult],
        redundant_pairs: list[RedundantPair],
    ) -> str:
        """生成纯文本报告。"""
        lines: list[str] = []
        lines.append("=" * 60)
        lines.append("因子分析报告")
        lines.append("=" * 60)

        lines.append("\n## IC 分析")
        lines.append(f"{'因子':<25} {'IC均值':>8} {'IR':>8} {'胜率':>6} {'评级':>4}")
        lines.append("-" * 60)
        for ic in ic_summaries:
            lines.append(
                f"{ic.factor_name:<25} {ic.mean:>8.4f} {ic.ir:>8.4f} "
                f"{ic.win_rate:>6.1%} {ic.grade:>4}"
            )

        if quantile_results:
            lines.append("\n## 分层分析")
            lines.append(f"{'因子':<25} {'多空收益':>10}")
            lines.append("-" * 40)
            for qr in quantile_results:
                lines.append(f"{qr.factor_name:<25} {qr.spread:>10.4f}")

        if redundant_pairs:
            lines.append("\n## 冗余因子")
            for p in redundant_pairs:
                lines.append(f"  {p.factor_a} ↔ {p.factor_b}: {p.correlation:.4f}")

        lines.append("=" * 60)
        return "\n".join(lines)


def _html_header() -> str:
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>因子分析报告</title>
<style>
body { font-family: -apple-system, "Microsoft YaHei", sans-serif; margin: 2em; }
table { border-collapse: collapse; width: 100%; margin: 1em 0; }
th, td { border: 1px solid #ddd; padding: 8px; text-align: right; }
th { background: #4a5568; color: white; text-align: center; }
td:first-child { text-align: left; }
.grade-A { color: #38a169; font-weight: bold; }
.grade-B { color: #3182ce; }
.grade-C { color: #d69e2e; }
.grade-D { color: #718096; }
h2 { color: #2d3748; border-bottom: 2px solid #4a5568; padding-bottom: 0.3em; }
</style>
</head>
<body>
<h1>因子分析报告</h1>"""


def _html_ic_table(ic_list: list[ICSeries]) -> str:
    if not ic_list:
        return "<h2>IC 分析</h2><p>无数据</p>"
    rows = ""
    for ic in ic_list:
        rows += (
            f"<tr>"
            f"<td>{ic.factor_name}</td>"
            f"<td>{ic.mean:.4f}</td>"
            f"<td>{ic.std:.4f}</td>"
            f"<td>{ic.ir:.4f}</td>"
            f"<td>{ic.win_rate:.1%}</td>"
            f'<td class="grade-{ic.grade}">{ic.grade}</td>'
            f"</tr>"
        )
    return f"""
<h2>IC 分析</h2>
<table>
<tr><th>因子</th><th>IC均值</th><th>IC标准差</th><th>IR</th><th>胜率</th><th>评级</th></tr>
{rows}
</table>"""


def _html_quantile_table(qr_list: list[QuantileResult]) -> str:
    if not qr_list:
        return "<h2>分层分析</h2><p>无数据</p>"
    rows = ""
    for qr in qr_list:
        q_returns = " | ".join(f"Q{q}: {r:.4f}" for q, r in sorted(qr.returns_by_q.items()))
        rows += f"<tr><td>{qr.factor_name}</td><td>{qr.spread:.4f}</td><td>{q_returns}</td></tr>"
    return f"""
<h2>分层分析</h2>
<table>
<tr><th>因子</th><th>多空收益</th><th>各分层收益</th></tr>
{rows}
</table>"""


def _html_redundant(pairs: list[RedundantPair]) -> str:
    if not pairs:
        return "<h2>冗余因子</h2><p>未发现冗余因子</p>"
    rows = ""
    for p in pairs:
        rows += f"<tr><td>{p.factor_a}</td><td>{p.factor_b}</td><td>{p.correlation:.4f}</td></tr>"
    return f"""
<h2>冗余因子</h2>
<table>
<tr><th>因子 A</th><th>因子 B</th><th>相关系数</th></tr>
{rows}
</table>"""


def _html_footer() -> str:
    return "<p>生成时间: " + pd.Timestamp.now().strftime("%Y-%m-%d %H:%M") + "</p></body></html>"
