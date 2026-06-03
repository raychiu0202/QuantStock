"""BacktestEvaluator — 多维度回测结果评估。

三个维度评估：
1. 准确性：收益率、回撤等计算是否可靠
2. 合理性：结果是否符合市场规律
3. 策略价值：相比基准的超额收益和风险调整收益

输出 ABCD 四级评级。

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

from dataclasses import dataclass

from qs.backtest.types import BacktestResult

__all__ = ["BacktestEvaluator", "EvaluationReport"]


@dataclass(frozen=True)
class EvaluationReport:
    """回测结果评估报告。"""

    # 一、准确性
    total_return: float
    annual_return: float
    max_drawdown: float

    # 二、合理性
    sharpe_ratio: float
    profit_factor: float
    max_consecutive_losses: int
    avg_hold_days: float
    num_trades: int
    win_rate: float

    # 三、策略价值
    alpha: float

    # 四、评级
    grade: str
    summary: str


class BacktestEvaluator:
    """回测结果多维度评估。

    使用方式::

        evaluator = BacktestEvaluator()
        report = evaluator.evaluate(result, benchmark_return=10.0)
        print(f"{report.grade}: {report.summary}")
    """

    def evaluate(
        self,
        result: BacktestResult,
        benchmark_return: float = 0.0,
    ) -> EvaluationReport:
        """评估回测结果。

        Args:
            result: 回测结果。
            benchmark_return: 基准收益率（如买入持有收益 %）。

        Returns:
            EvaluationReport 含评级和详细指标。
        """
        pf = result.portfolio
        initial = pf.initial_cash
        final = pf.current_equity
        total_return = (final / initial - 1) * 100

        # 年化收益
        days = result.bars_processed
        annual_return = ((final / initial) ** (245 / days) - 1) * 100 if days > 0 else 0.0

        # 最大回撤
        max_dd = 0.0
        peak = initial
        for snap in pf.equity_curve:
            if snap.total_equity > peak:
                peak = snap.total_equity
            dd = (peak - snap.total_equity) / peak * 100
            if dd > max_dd:
                max_dd = dd

        # 交易统计
        trades = pf.trades
        sells = [t for t in trades if t.side == "sell"]
        buys = [t for t in trades if t.side == "buy"]

        # 胜率
        wins = 0
        total_profit = 0.0
        total_loss = 0.0
        for i, sell in enumerate(sells):
            if i < len(buys):
                buy_cost = buys[i].price * buys[i].quantity + buys[i].commission
                sell_rev = sell.price * sell.quantity - sell.commission - sell.stamp_duty
                pnl = sell_rev - buy_cost
                if pnl > 0:
                    wins += 1
                    total_profit += pnl
                else:
                    total_loss += abs(pnl)
        win_rate = (wins / len(sells) * 100) if sells else 0.0

        # 盈亏比
        profit_factor = (
            total_profit / total_loss
            if total_loss > 0
            else float("inf")
            if total_profit > 0
            else 0.0
        )

        # 最大连亏
        max_consec_loss = 0
        current_streak = 0
        for i, sell in enumerate(sells):
            if i < len(buys):
                buy_cost = buys[i].price * buys[i].quantity + buys[i].commission
                sell_rev = sell.price * sell.quantity - sell.commission - sell.stamp_duty
                if sell_rev < buy_cost:
                    current_streak += 1
                    max_consec_loss = max(max_consec_loss, current_streak)
                else:
                    current_streak = 0

        # 平均持仓天数
        hold_days_list: list[int] = []
        for i, sell in enumerate(sells):
            if i < len(buys):
                delta = (sell.timestamp - buys[i].timestamp).days
                hold_days_list.append(delta)
        avg_hold_days = sum(hold_days_list) / len(hold_days_list) if hold_days_list else 0.0

        # 夏普比率（简化：用日收益率）
        if len(pf.equity_curve) > 1:
            daily_returns: list[float] = []
            for i in range(1, len(pf.equity_curve)):
                prev_eq = pf.equity_curve[i - 1].total_equity
                cur_eq = pf.equity_curve[i].total_equity
                if prev_eq > 0:
                    daily_returns.append((cur_eq - prev_eq) / prev_eq)
            if daily_returns:
                mean_r = sum(daily_returns) / len(daily_returns)
                var_r = sum((r - mean_r) ** 2 for r in daily_returns) / len(daily_returns)
                std_r = var_r**0.5
                sharpe = (mean_r / std_r * 15.87) if std_r > 0 else 0.0  # 年化
            else:
                sharpe = 0.0
        else:
            sharpe = 0.0

        # 超额收益
        alpha = total_return - benchmark_return

        # 评级
        grade, summary = self._grade(
            annual_return=annual_return,
            max_drawdown=max_dd,
            win_rate=win_rate,
            alpha=alpha,
            num_trades=len(trades),
        )

        return EvaluationReport(
            total_return=round(total_return, 2),
            annual_return=round(annual_return, 2),
            max_drawdown=round(max_dd, 2),
            sharpe_ratio=round(sharpe, 2),
            profit_factor=round(profit_factor, 2) if profit_factor != float("inf") else 999.0,
            max_consecutive_losses=max_consec_loss,
            avg_hold_days=round(avg_hold_days, 1),
            num_trades=len(trades),
            win_rate=round(win_rate, 2),
            alpha=round(alpha, 2),
            grade=grade,
            summary=summary,
        )

    def _grade(
        self,
        annual_return: float,
        max_drawdown: float,
        win_rate: float,
        alpha: float,
        num_trades: int,
    ) -> tuple[str, str]:
        """计算评级。"""
        # 交易次数太少，评级降一级
        min_trades = num_trades >= 4

        a_conditions = [
            annual_return > 10,
            max_drawdown < 15,
            win_rate > 40,
            alpha > 0,
        ]
        b_conditions = [
            annual_return > 5,
            max_drawdown < 20,
            win_rate > 30,
            alpha > -5,
        ]

        if sum(a_conditions) >= 3 and min_trades:
            return "A", "策略可实战：收益达标、风险可控、超额收益为正"
        if sum(b_conditions) >= 3 and min_trades:
            return "B", "策略有潜力：收益尚可，建议优化参数或筛选条件"
        if annual_return > 0:
            return "C", "策略需优化：正收益但不稳定，需调整入场/出场条件"
        return "D", "策略不可用：亏损状态，需重新审视策略逻辑或选股范围"
