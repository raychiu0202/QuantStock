"""回测结果评估 — 硬约束 + 策略健康诊断。

硬约束（H*）：违反说明系统有 bug。
健康诊断（S*）：帮助用户判断策略是否有效。
策略价值（V*）：判断策略是否值得实盘使用。

依赖约束（architecture §5）：
    backtest 可依赖所有领域模块，不可依赖 execution / reporting。
"""

from __future__ import annotations

from qs.backtest.types import BacktestResult

__all__ = ["validate_backtest", "BacktestWarning"]


class BacktestWarning:
    """一条评估警告。"""

    __slots__ = ("code", "message", "detail", "is_hard")

    def __init__(self, code: str, message: str, detail: str, *, is_hard: bool) -> None:
        self.code = code
        self.message = message
        self.detail = detail
        self.is_hard = is_hard

    def __str__(self) -> str:
        tag = "HARD" if self.is_hard else "SOFT"
        return f"[{tag}] {self.code}: {self.message} — {self.detail}"


def validate_backtest(
    result: BacktestResult,
    *,
    benchmark_return: float | None = None,
) -> tuple[BacktestWarning, ...]:
    """对回测结果执行全部评估检查。"""
    warnings: list[BacktestWarning] = []
    pf = result.portfolio
    curve = pf.equity_curve
    trades = pf.trades

    # ── 硬约束 ──

    # H1: 现金不能为负
    min_cash = min((s.cash for s in curve), default=0.0)
    if min_cash < 0:
        warnings.append(
            BacktestWarning(
                "H1",
                f"现金出现负数（最低 {min_cash:.2f} 元）",
                "系统存在 bug：买入金额超过可用现金",
                is_hard=True,
            )
        )

    # H2: 权益始终为正
    min_equity = min((s.total_equity for s in curve), default=0.0)
    if min_equity <= 0:
        warnings.append(
            BacktestWarning(
                "H2",
                f"权益出现非正值（最低 {min_equity:.2f} 元）",
                "账户总资产不应为零或负数",
                is_hard=True,
            )
        )

    # H3: 回撤不超过 100%
    if curve:
        import numpy as np

        equities = [s.total_equity for s in curve]
        peaks = np.maximum.accumulate(equities)
        max_dd = float(max((peaks - np.array(equities)) / peaks)) if max(peaks) > 0 else 0.0
        if max_dd > 1.0:
            warnings.append(
                BacktestWarning(
                    "H3",
                    f"最大回撤 {max_dd * 100:.2f}% 超过 100%",
                    "回撤不可能超过全部本金",
                    is_hard=True,
                )
            )

    # H4: 成交价为正
    for t in trades:
        if t.price <= 0:
            warnings.append(
                BacktestWarning(
                    "H4",
                    f"成交价非正（{t.side} @ {t.price}）",
                    "股价不可能是 0 或负数",
                    is_hard=True,
                )
            )
            break

    # H5: 持仓量非负
    for s in curve:
        if s.position_value < 0:
            warnings.append(
                BacktestWarning(
                    "H5",
                    "持仓市值为负",
                    "持仓价值不应为负数（不允许裸做空）",
                    is_hard=True,
                )
            )
            break

    # ── 策略健康诊断 ──

    # 计算基础指标
    initial = pf.initial_cash
    final = pf.current_equity
    total_pnl = final - initial
    total_return_pct = (total_pnl / initial * 100) if initial else 0.0

    # 交易配对
    buys = []
    round_trips = []
    for t in trades:
        if t.side == "buy":
            buys.append(t)
        elif t.side == "sell" and buys:
            round_trips.append((buys.pop(0), t))

    wins = sum(1 for bt, st in round_trips if st.price * st.quantity > bt.price * bt.quantity)
    win_rate = (wins / len(round_trips) * 100) if round_trips else 0.0

    # 盈亏比
    profit_sum = 0.0
    loss_sum = 0.0
    for bt, st in round_trips:
        pnl = (st.price - bt.price) * min(bt.quantity, st.quantity)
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

    total_commission = sum(t.commission + t.stamp_duty for t in trades)

    # S1: 胜率极端
    if len(round_trips) >= 2 and win_rate == 0.0:
        warnings.append(
            BacktestWarning(
                "S1",
                f"胜率 0%（{len(round_trips)} 笔交易全部亏损）",
                "策略可能在当前行情下无效，建议增加过滤条件或换策略",
                is_hard=False,
            )
        )
    elif len(round_trips) >= 2 and win_rate == 100.0:
        warnings.append(
            BacktestWarning(
                "S1",
                f"胜率 100%（{len(round_trips)} 笔交易全部盈利）",
                "可能是过拟合或数据太少，建议用更长区间验证",
                is_hard=False,
            )
        )

    # S2: 盈亏比 = 0
    if round_trips and profit_factor == 0.0:
        warnings.append(
            BacktestWarning(
                "S2",
                "盈亏比 0.00（只有亏损没有盈利）",
                "策略没有捕捉到任何上涨行情",
                is_hard=False,
            )
        )

    # S3: 交易次数过少或过多
    n_trades = len(trades)
    if 0 < n_trades < 4:
        warnings.append(
            BacktestWarning(
                "S3",
                f"交易次数仅 {n_trades} 次",
                "交易太少，统计意义不足，建议用更长区间或更敏感的参数",
                is_hard=False,
            )
        )
    elif n_trades > result.bars_processed * 0.5 and result.bars_processed > 20:
        warnings.append(
            BacktestWarning(
                "S3",
                f"交易次数 {n_trades}（占 bar 数的 {n_trades / result.bars_processed * 100:.0f}%）",
                "交易过于频繁，大部分利润被手续费吃掉",
                is_hard=False,
            )
        )

    # S4: 回撤/收益比
    if curve and total_return_pct > 0:
        equities = [s.total_equity for s in curve]
        import numpy as np

        peaks = np.maximum.accumulate(equities)
        dd_pct = float(max((peaks - np.array(equities)) / peaks)) * 100
        if dd_pct > 0:
            dd_return_ratio = dd_pct / total_return_pct
            if dd_return_ratio > 10:
                warnings.append(
                    BacktestWarning(
                        "S4",
                        f"风险收益比 {dd_return_ratio:.1f}:1"
                        f"（回撤 {dd_pct:.1f}% 换 {total_return_pct:.1f}% 收益）",
                        "承担了巨大风险只换来一点收益，性价比很低",
                        is_hard=False,
                    )
                )

    # S5: 年化收益 < -10%
    trading_days = len(curve)
    if trading_days > 20 and initial > 0:
        ann_return = ((final / initial) ** (244 / trading_days) - 1) * 100
        if ann_return < -10.0:
            warnings.append(
                BacktestWarning(
                    "S5",
                    f"年化收益率 {ann_return:.1f}%",
                    "每年稳定亏损超过 10%，不如存银行",
                    is_hard=False,
                )
            )

    # S6: 手续费占比过高（相对总亏损）
    if total_pnl < 0 and total_commission > 0:
        fee_ratio = total_commission / abs(total_pnl)
        if fee_ratio > 0.3:
            warnings.append(
                BacktestWarning(
                    "S6",
                    f"手续费占总亏损的 {fee_ratio * 100:.0f}%"
                    f"（{total_commission:.0f} / {abs(total_pnl):.0f} 元）",
                    "大部分亏损来自手续费，策略本身问题不大但交易太频繁",
                    is_hard=False,
                )
            )

    # S7: 单笔最大亏损过大
    if round_trips and initial > 0:
        trade_pnls = [
            (st.price - bt.price) * min(bt.quantity, st.quantity) for bt, st in round_trips
        ]
        max_loss = min(trade_pnls)
        if max_loss < 0 and abs(max_loss) > initial * 0.05:
            warnings.append(
                BacktestWarning(
                    "S7",
                    f"单笔最大亏损 {abs(max_loss):.0f} 元"
                    f"（占本金 {abs(max_loss) / initial * 100:.1f}%）",
                    "单笔亏损超过本金 5%，风险偏高，建议加止损",
                    is_hard=False,
                )
            )

    # ── 策略价值评估 ──

    # 计算年化收益和最大回撤（供 V 系列使用）
    max_dd_pct: float = 0.0
    if trading_days > 20 and initial > 0:
        ann_return = ((final / initial) ** (244 / trading_days) - 1) * 100
        if curve:
            import numpy as np

            equities = [s.total_equity for s in curve]
            peaks = np.maximum.accumulate(equities)
            max_dd_pct = float(max((peaks - np.array(equities)) / peaks)) * 100

    # V1: 基准对比 — 策略跑赢买入持有了吗？
    if benchmark_return is not None and total_return_pct is not None:
        alpha = total_return_pct - benchmark_return * 100
        if alpha < -5.0:
            warnings.append(
                BacktestWarning(
                    "V1",
                    f"跑输买入持有 {abs(alpha):.1f}%"
                    f"（策略 {total_return_pct:+.1f}% vs 基准 {benchmark_return * 100:+.1f}%）",
                    "策略收益不如直接买入持有，除非策略提供了更好的风控（更低回撤）",
                    is_hard=False,
                )
            )
        elif alpha > 10.0:
            # 跑赢太多也要警惕——可能过拟合
            pass  # 正面的不做警告

    # V2: Calmar 比率 — 年化收益/最大回撤
    if max_dd_pct > 1.0 and ann_return != 0.0:
        calmar = ann_return / max_dd_pct
        if calmar < 0.3 and ann_return > 0:
            warnings.append(
                BacktestWarning(
                    "V2",
                    f"Calmar 比率 {calmar:.2f}（年化 {ann_return:+.1f}% / 回撤 {max_dd_pct:.1f}%）",
                    "每承受 1% 回撤只换来不到 0.3% 年化收益，风险收益效率低",
                    is_hard=False,
                )
            )

    # V3: 交易成本敏感度 — 佣金翻倍后还赚钱吗？
    if total_return_pct > 0 and total_commission > 0 and initial > 0:
        # 模拟佣金翻倍
        extra_commission = total_commission  # 翻倍 = 再加一份
        adjusted_pnl = total_pnl - extra_commission
        if adjusted_pnl < 0:
            warnings.append(
                BacktestWarning(
                    "V3",
                    f"佣金翻倍后策略亏损"
                    f"（原始利润 {total_pnl:.0f} 元，翻倍佣金 {total_commission * 2:.0f} 元）",
                    "策略利润太薄，交易成本稍有上升就会亏损，实战中滑点更大时更危险",
                    is_hard=False,
                )
            )

    return tuple(warnings)
