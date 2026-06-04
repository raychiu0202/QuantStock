"""PortfolioEvaluator — 组合级评估指标。

基于 equity curve 计算组合级指标：
- 组合夏普比率：风险调整收益
- Sortino 比率：只惩罚下行波动
- 分散化比率：等权组合波动率 / 实际组合波动率

依赖约束（architecture §5）：
    execution 可依赖所有模块。

使用方式::

    from qs.execution.portfolio_evaluator import PortfolioEvaluator

    evaluator = PortfolioEvaluator()
    metrics = evaluator.evaluate(result.portfolio)
    print(f"夏普: {metrics.sharpe:.2f}, Sortino: {metrics.sortino:.2f}")
"""

from __future__ import annotations

from dataclasses import dataclass

from qs.portfolio.portfolio import Portfolio
from qs.portfolio.snapshot import EquitySnapshot

__all__ = ["PortfolioEvaluator", "PortfolioMetrics"]


@dataclass(frozen=True)
class PortfolioMetrics:
    """组合级评估指标。

    Attributes:
        total_return: 总收益率（%）。
        annual_return: 年化收益率（%）。
        annual_volatility: 年化波动率（%）。
        max_drawdown: 最大回撤（0~1）。
        sharpe_ratio: 夏普比率（无风险利率默认 2%）。
        sortino_ratio: Sortino 比率（只惩罚下行波动）。
        calmar_ratio: 年化收益 / 最大回撤。
        diversification_ratio: 分散化比率（需多品种数据）。
        num_trading_days: 交易天数。
    """

    total_return: float
    annual_return: float
    annual_volatility: float
    max_drawdown: float
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float
    diversification_ratio: float
    num_trading_days: int


def _daily_returns_from_curve(curve: list[EquitySnapshot]) -> list[float]:
    """从权益曲线提取日收益率。"""
    if len(curve) < 2:
        return []
    returns = []
    for i in range(1, len(curve)):
        prev = curve[i - 1].total_equity
        curr = curve[i].total_equity
        if prev > 0:
            returns.append(curr / prev - 1)
    return returns


def _mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def _std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    m = _mean(values)
    return (sum((v - m) ** 2 for v in values) / len(values)) ** 0.5


def _downside_std(values: list[float]) -> float:
    """下行标准差（只计算负收益）。"""
    negatives = [v for v in values if v < 0]
    if not negatives:
        return 0.0
    m = _mean(negatives)
    return (sum((v - m) ** 2 for v in negatives) / len(negatives)) ** 0.5


def _max_drawdown(curve: list[EquitySnapshot]) -> float:
    """最大回撤。"""
    if not curve:
        return 0.0
    peak = 0.0
    max_dd = 0.0
    for snap in curve:
        if snap.total_equity > peak:
            peak = snap.total_equity
        if peak > 0:
            dd = (peak - snap.total_equity) / peak
            if dd > max_dd:
                max_dd = dd
    return max_dd


class PortfolioEvaluator:
    """组合级评估指标计算。"""

    def evaluate(
        self,
        portfolio: Portfolio,
        risk_free_rate: float = 0.02,
        prices: dict | None = None,
    ) -> PortfolioMetrics:
        """计算组合级指标。

        Args:
            portfolio: 回测后的 Portfolio。
            risk_free_rate: 无风险年利率（默认 2%）。
            prices: 可选，各品种价格序列（用于计算分散化比率）。
        """
        curve = portfolio.equity_curve
        initial = portfolio.initial_cash
        # 优先从 equity curve 取最终权益
        final = curve[-1].total_equity if curve else portfolio.current_equity

        # 总收益
        total_return = (final / initial - 1) * 100 if initial > 0 else 0.0

        # 年化收益
        days = len(curve)
        annual_return = (
            ((final / initial) ** (245 / days) - 1) * 100 if days > 0 and initial > 0 else 0.0
        )

        # 日收益率
        daily_rets = _daily_returns_from_curve(curve)

        # 年化波动率
        daily_std = _std(daily_rets)
        annual_vol = daily_std * (245**0.5) * 100 if daily_rets else 0.0

        # 最大回撤
        max_dd = _max_drawdown(curve)

        # 夏普比率
        daily_rf = risk_free_rate / 245
        excess = [r - daily_rf for r in daily_rets]
        excess_std = _std(excess) if len(excess) >= 2 else 0.0
        sharpe = (_mean(excess) * 245**0.5 / _std(excess)) if excess_std > 0 else 0.0

        # Sortino 比率
        ds = _downside_std(daily_rets) * (245**0.5)
        sortino = ((_mean(daily_rets) - daily_rf) * 245) / ds if ds > 0 else 0.0

        # Calmar 比率
        calmar = annual_return / (max_dd * 100) if max_dd > 0 else 0.0

        # 分散化比率
        div_ratio = 0.0
        if prices and len(prices) > 1:
            div_ratio = self._diversification_ratio(prices, daily_rets)

        return PortfolioMetrics(
            total_return=total_return,
            annual_return=annual_return,
            annual_volatility=annual_vol,
            max_drawdown=max_dd,
            sharpe_ratio=sharpe,
            sortino_ratio=sortino,
            calmar_ratio=calmar,
            diversification_ratio=div_ratio,
            num_trading_days=days,
        )

    @staticmethod
    def _diversification_ratio(
        prices: dict,
        portfolio_daily_returns: list[float],
    ) -> float:
        """分散化比率 = 加权平均个股波动率 / 组合波动率。

        > 1 说明分散化有效（组合波动率低于个股波动率的加权平均）。
        """
        # 计算各品种的年化波动率
        volatilities: list[float] = []
        for price_list in prices.values():
            if len(price_list) < 3:
                continue
            rets = [(price_list[i] / price_list[i - 1] - 1) for i in range(1, len(price_list))]
            volatilities.append(_std(rets) * (245**0.5))

        if len(volatilities) < 2:
            return 0.0

        # 等权平均波动率
        avg_vol = sum(volatilities) / len(volatilities)

        # 组合波动率
        port_vol = _std(portfolio_daily_returns) * (245**0.5) if portfolio_daily_returns else 0.0

        if port_vol == 0:
            return 0.0

        return avg_vol / port_vol

    def format_report(self, metrics: PortfolioMetrics) -> str:
        """格式化输出报告。"""
        lines = [
            "=== 组合级评估指标 ===",
            f"  总收益率:    {metrics.total_return:+.2f}%",
            f"  年化收益率:  {metrics.annual_return:+.2f}%",
            f"  年化波动率:  {metrics.annual_volatility:.2f}%",
            f"  最大回撤:    {metrics.max_drawdown:.2%}",
            f"  夏普比率:    {metrics.sharpe_ratio:.2f}",
            f"  Sortino:     {metrics.sortino_ratio:.2f}",
            f"  Calmar:      {metrics.calmar_ratio:.2f}",
            f"  分散化比率:  {metrics.diversification_ratio:.2f}",
            f"  交易天数:    {metrics.num_trading_days}",
        ]
        return "\n".join(lines)
