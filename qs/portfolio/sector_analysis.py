"""SectorAnalysis — 组合行业暴露分析。

分析组合中各行业的权重分布、集中度、合规性。
核心指标：
- 行业权重分布（sector → weight%）
- HHI 集中度指数（1/N 为均匀，1.0 为完全集中）
- 行业违规检查（是否超过权重上限）

依赖约束（architecture §5）：
    portfolio 可依赖 commons + market，不依赖其他业务模块。

使用方式::

    from qs.portfolio.sector_analysis import SectorAnalysis
    from qs.market.sector import SectorClassifier

    analysis = SectorAnalysis(portfolio, SectorClassifier())
    report = analysis.report()
    print(f"HHI: {report.hhi:.2f}, 最大行业: {report.max_sector}")
"""

from __future__ import annotations

from dataclasses import dataclass

from qs.commons.types import Symbol
from qs.market.sector import SectorClassifier
from qs.portfolio.portfolio import Portfolio

__all__ = ["SectorAnalysis", "SectorReport"]


@dataclass(frozen=True)
class SectorReport:
    """行业暴露分析报告。

    Attributes:
        sector_weights: 行业 → 权重（0~1，总和 1.0）。
        sector_symbols: 行业 → 品种列表。
        num_sectors: 覆盖行业数。
        hhi: Herfindahl-Hirschman 集中度指数（1/num_sectors 为均匀，1.0 为完全集中）。
        max_sector: 权重最高的行业名称。
        max_sector_weight: 最高行业权重（0~1）。
    """

    sector_weights: dict[str, float]
    sector_symbols: dict[str, list[Symbol]]
    num_sectors: int
    hhi: float
    max_sector: str
    max_sector_weight: float

    def violations(self, max_sector_weight: float = 1.0) -> list[str]:
        """检查超过行业权重上限的行业。

        Args:
            max_sector_weight: 单行业权重上限（0~1）。

        Returns:
            违规描述列表。
        """
        result: list[str] = []
        for sector, weight in self.sector_weights.items():
            if weight > max_sector_weight:
                result.append(f"{sector} 权重 {weight:.1%} 超过上限 {max_sector_weight:.1%}")
        return result


class SectorAnalysis:
    """组合行业暴露分析。

    给定 Portfolio 和 SectorClassifier，计算行业分布和集中度。
    """

    def __init__(self, portfolio: Portfolio, classifier: SectorClassifier) -> None:
        self._portfolio = portfolio
        self._classifier = classifier

    def report(self) -> SectorReport:
        """生成行业暴露分析报告。"""
        # 1. 按行业汇总持仓市值
        sector_value: dict[str, float] = {}
        sector_symbols: dict[str, list[Symbol]] = {}

        for sym, pos in self._portfolio.positions.items():
            if pos.quantity <= 0:
                continue
            sector = self._classifier.classify(sym)
            sector_value[sector] = sector_value.get(sector, 0.0) + pos.market_value
            sector_symbols.setdefault(sector, []).append(sym)

        if not sector_value:
            return SectorReport(
                sector_weights={},
                sector_symbols={},
                num_sectors=0,
                hhi=0.0,
                max_sector="",
                max_sector_weight=0.0,
            )

        # 2. 按持仓总市值归一化（不含现金）
        total_position = sum(sector_value.values())
        if total_position <= 0:
            return SectorReport(
                sector_weights={},
                sector_symbols={},
                num_sectors=0,
                hhi=0.0,
                max_sector="",
                max_sector_weight=0.0,
            )

        # 3. 计算权重
        sector_weights = {s: v / total_position for s, v in sector_value.items()}

        # 4. HHI 集中度指数
        hhi = sum(w * w for w in sector_weights.values())

        # 5. 最大行业
        max_sector = max(sector_weights, key=lambda s: sector_weights[s])
        max_weight = sector_weights[max_sector]

        return SectorReport(
            sector_weights=sector_weights,
            sector_symbols=sector_symbols,
            num_sectors=len(sector_weights),
            hhi=hhi,
            max_sector=max_sector,
            max_sector_weight=max_weight,
        )

    def format_report(self, report: SectorReport) -> str:
        """格式化为可读文本。"""
        lines = ["=== 行业暴露分析 ==="]
        if report.num_sectors == 0:
            lines.append("  无持仓")
            return "\n".join(lines)

        lines.append(f"  覆盖行业: {report.num_sectors} 个")
        lines.append(f"  HHI 集中度: {report.hhi:.3f} (均匀={1 / report.num_sectors:.3f})")
        lines.append(f"  最大行业: {report.max_sector} ({report.max_sector_weight:.1%})")
        lines.append("")

        for sector, weight in sorted(report.sector_weights.items(), key=lambda x: -x[1]):
            syms = report.sector_symbols.get(sector, [])
            sym_str = ", ".join(str(s) for s in syms)
            lines.append(f"  {sector:8s} {weight:6.1%}  ({sym_str})")

        return "\n".join(lines)
