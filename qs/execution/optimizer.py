"""PortfolioOptimizer — 组合权重优化器。

给定 N 个品种的历史价格，寻找最优权重分配。
支持三种方法：等权、反波动率、风险平价。
支持约束：单品种权重上限、行业集中度上限。

依赖约束（architecture §5）：
    execution 可依赖所有模块。

使用方式::

    from qs.execution.optimizer import PortfolioOptimizer
    from qs.market.sector import SectorClassifier

    opt = PortfolioOptimizer(
        max_symbol_weight=0.30,
        max_sector_weight=0.40,
        sector_classifier=SectorClassifier(),
    )
    result = opt.optimize(prices, method="risk_parity")
    print(f"推荐权重: {result.weights}")
    print(f"预期夏普: {result.expected_sharpe:.2f}")
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from qs.commons.types import Symbol
from qs.portfolio.weights import equal_weight, inverse_volatility, risk_parity

if TYPE_CHECKING:
    from qs.market.sector import SectorClassifier

__all__ = ["PortfolioOptimizer", "OptimizationResult"]


def _daily_returns(prices: list[float]) -> list[float]:
    if len(prices) < 2:
        return []
    return [(prices[i] / prices[i - 1] - 1) for i in range(1, len(prices))]


def _mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def _std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    m = _mean(values)
    return float((sum((v - m) ** 2 for v in values) / len(values)) ** 0.5)


@dataclass(frozen=True)
class OptimizationResult:
    """优化结果。

    Attributes:
        weights: 品种 → 推荐权重（总和 1.0）。
        method: 优化方法名称。
        expected_return: 预期年化收益率（%）。
        expected_volatility: 预期年化波动率（%）。
        expected_sharpe: 预期夏普比率。
        constrained: 是否经过约束调整。
    """

    weights: dict[Symbol, float]
    method: str
    expected_return: float
    expected_volatility: float
    expected_sharpe: float
    constrained: bool = False


class PortfolioOptimizer:
    """组合权重优化器。

    根据历史价格数据，计算最优权重分配。
    支持权重上限和行业集中度约束。
    """

    def __init__(
        self,
        max_symbol_weight: float = 1.0,
        max_sector_weight: float = 1.0,
        sector_classifier: SectorClassifier | None = None,
        risk_free_rate: float = 0.02,
    ) -> None:
        """初始化优化器。

        Args:
            max_symbol_weight: 单品种权重上限（0~1）。
            max_sector_weight: 行业集中度上限（0~1）。
            sector_classifier: SectorClassifier 实例。
            risk_free_rate: 无风险利率（年化）。
        """
        self._max_symbol = max_symbol_weight
        self._max_sector = max_sector_weight
        self._classifier = sector_classifier
        self._rf = risk_free_rate

    def optimize(
        self,
        prices: dict[Symbol, list[float]],
        method: str = "risk_parity",
    ) -> OptimizationResult:
        """执行权重优化。

        Args:
            prices: 品种 → 价格序列。
            method: 优化方法（equal_weight / inverse_volatility / risk_parity）。

        Returns:
            优化结果。
        """
        if not prices:
            return OptimizationResult(
                weights={},
                method=method,
                expected_return=0.0,
                expected_volatility=0.0,
                expected_sharpe=0.0,
            )

        syms = sorted(prices.keys())

        # 1. 计算原始权重
        if method == "equal_weight":
            weights = equal_weight(syms)
        elif method == "inverse_volatility":
            weights = inverse_volatility(prices)
        elif method == "risk_parity":
            weights = risk_parity(prices)
        else:
            raise ValueError(f"未知优化方法: {method}")

        # 2. 应用约束
        constrained = False
        if self._max_symbol < 1.0:
            weights, c = self._apply_symbol_constraint(weights)
            constrained = constrained or c
        if self._max_sector < 1.0 and self._classifier is not None:
            weights, c = self._apply_sector_constraint(weights)
            constrained = constrained or c

        # 3. 计算预期指标
        exp_ret, exp_vol, exp_sharpe = self._estimate_metrics(weights, prices)

        return OptimizationResult(
            weights=weights,
            method=method,
            expected_return=exp_ret,
            expected_volatility=exp_vol,
            expected_sharpe=exp_sharpe,
            constrained=constrained,
        )

    def compare(self, prices: dict[Symbol, list[float]]) -> dict[str, OptimizationResult]:
        """对比三种方法的优化结果。

        Returns:
            方法名 → 优化结果。
        """
        results = {}
        for method in ("equal_weight", "inverse_volatility", "risk_parity"):
            results[method] = self.optimize(prices, method=method)
        return results

    def _apply_symbol_constraint(
        self,
        weights: dict[Symbol, float],
    ) -> tuple[dict[Symbol, float], bool]:
        """应用单品种权重上限约束。"""
        constrained = False
        changed = True
        while changed:
            changed = False
            for sym in weights:
                if weights[sym] > self._max_symbol:
                    # 截断并重新分配超出部分
                    excess = weights[sym] - self._max_symbol
                    weights[sym] = self._max_symbol
                    # 按比例分配给未超限品种
                    below = {s: w for s, w in weights.items() if w < self._max_symbol}
                    total_below = sum(below.values())
                    if total_below > 0:
                        for s in below:
                            weights[s] += excess * (below[s] / total_below)
                    changed = True
                    constrained = True

            # 归一化
            total = sum(weights.values())
            if total > 0:
                weights = {s: w / total for s, w in weights.items()}

        return weights, constrained

    def _apply_sector_constraint(
        self,
        weights: dict[Symbol, float],
    ) -> tuple[dict[Symbol, float], bool]:
        """应用行业集中度约束（单次裁剪 + 归一化）。

        如果约束不可行（如 2 个行业各上限 30%，总上限 60% < 100%），
        则在归一化后可能仍超限，但不会无限循环。
        """
        if self._classifier is None:
            return weights, False

        # 按行业汇总
        sector_w: dict[str, float] = {}
        sector_syms: dict[str, list[Symbol]] = {}
        for sym, w in weights.items():
            sector = self._classifier.classify(sym)
            sector_w[sector] = sector_w.get(sector, 0.0) + w
            sector_syms.setdefault(sector, []).append(sym)

        # 裁剪超限行业
        constrained = False
        for sector, sw in sector_w.items():
            if sw > self._max_sector:
                scale = self._max_sector / sw
                for sym in sector_syms[sector]:
                    weights[sym] *= scale
                constrained = True

        # 将裁剪出的份额按比例分配给未超限行业
        total_below = sum(sw for sw in sector_w.values() if sw <= self._max_sector)
        excess = 1.0 - sum(weights.values())
        if excess > 1e-9 and total_below > 0:
            for sector, sw in sector_w.items():
                if sw <= self._max_sector:
                    share = sw / total_below
                    for sym in sector_syms[sector]:
                        weights[sym] += excess * share * (weights[sym] / sw if sw > 0 else 0)

        # 归一化
        total = sum(weights.values())
        if total > 0:
            weights = {s: w / total for s, w in weights.items()}

        return weights, constrained

    def _estimate_metrics(
        self,
        weights: dict[Symbol, float],
        prices: dict[Symbol, list[float]],
    ) -> tuple[float, float, float]:
        """估算组合预期指标。

        Returns:
            (预期年化收益率%, 预期年化波动率%, 预期夏普比率)
        """
        syms = sorted(weights.keys())
        n = len(syms)
        if n == 0:
            return 0.0, 0.0, 0.0

        # 各品种收益率统计
        rets = {sym: _daily_returns(prices[sym]) for sym in syms}
        means = {sym: _mean(r) for sym, r in rets.items()}
        vols = {sym: _std(r) for sym, r in rets.items()}

        # 组合预期收益 = Σ w_i * mean_i * 245
        exp_daily_ret = sum(weights[sym] * means[sym] for sym in syms)
        exp_annual_ret = exp_daily_ret * 245 * 100

        # 组合预期波动率（简化：忽略相关性）
        # σ_p ≈ sqrt(Σ w_i² σ_i²)
        port_var = sum((weights[sym] * vols[sym]) ** 2 for sym in syms)
        exp_annual_vol = float(port_var**0.5) * (245**0.5) * 100

        # 夏普比率
        exp_sharpe = (
            (exp_annual_ret / 100 - self._rf) / (exp_annual_vol / 100)
            if exp_annual_vol > 0
            else 0.0
        )

        return exp_annual_ret, exp_annual_vol, exp_sharpe

    def format_report(self, result: OptimizationResult) -> str:
        """格式化优化报告。"""
        lines = [
            f"=== 组合优化结果 ({result.method}) ===",
            f"  预期收益: {result.expected_return:+.2f}%",
            f"  预期波动: {result.expected_volatility:.2f}%",
            f"  预期夏普: {result.expected_sharpe:.2f}",
        ]
        if result.constrained:
            lines.append("  [经过约束调整]")
        lines.append("")
        lines.append("  推荐权重:")
        for sym, w in sorted(result.weights.items(), key=lambda x: -x[1]):
            lines.append(f"    {sym}: {w:.1%}")
        return "\n".join(lines)
