"""多股截面轮动回测引擎。

CrossSectionalEngine 在每个再平衡日用 ML 模型对全市场打分，
选 Top-N 等权持仓，跟踪权益曲线，输出收益/回撤/夏普等指标。

依赖约束（architecture §5）：
    backtest 可依赖所有领域模块，不可依赖 execution / reporting。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from qs.backtest.types import BacktestConfig, BacktestResult
from qs.broker.fees import FeeModel
from qs.commons.types import Symbol
from qs.ml.cross_sectional_trainer import CrossSectionalTrainer, StockScore
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.trade import Trade

__all__ = ["CrossSectionalEngine", "RotationResult"]

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_HUNDRED = 100
_TRADING_DAYS_PER_YEAR = 242


@dataclass(frozen=True)
class RotationResult:
    """轮动回测结果。

    Attributes:
        backtest_result: 原始 BacktestResult。
        total_return:    总收益率。
        annual_return:   年化收益率。
        max_drawdown:    最大回撤。
        sharpe_ratio:    夏普比率（无风险利率 3%）。
        n_rebalances:    再平衡次数。
        n_trades:        总交易笔数。
        grade:           评级（A/B/C/D）。
        final_equity:    最终权益。
        equity_curve:    每日权益序列（DataFrame: date, equity）。
    """

    backtest_result: BacktestResult
    total_return: float
    annual_return: float
    max_drawdown: float
    sharpe_ratio: float
    n_rebalances: int
    n_trades: int
    grade: str
    final_equity: float
    equity_curve: pd.DataFrame


class CrossSectionalEngine:
    """多股截面轮动回测引擎。

    流程：
    1. 每个再平衡日，用 ML 模型对全市场打分
    2. 选 Top-N，卖出不在 Top-N 的持仓
    3. 用等权方式买入新进 Top-N
    4. 每日更新市值，跟踪权益曲线

    Args:
        panel_df:        面板数据（date/symbol/因子列/close）。
        trainer:         已训练的 CrossSectionalTrainer。
        n_stocks:        持仓股票数（默认 10）。
        rebalance_days:  再平衡间隔（交易日，默认 20）。
        initial_cash:    初始资金。
        commission_rate: 佣金费率。
        stamp_duty_rate: 印花税费率。
        slippage_pct:    滑点比例。
    """

    def __init__(
        self,
        panel_df: pd.DataFrame,
        trainer: CrossSectionalTrainer | None = None,
        n_stocks: int = 10,
        rebalance_days: int = 20,
        initial_cash: float = 1_000_000.0,
        commission_rate: float = 0.0003,
        stamp_duty_rate: float = 0.001,
        slippage_pct: float = 0.001,
        walk_forward: bool = False,
        train_window: int = 120,
    ) -> None:
        self._panel = panel_df
        self._trainer = trainer
        self._n_stocks = n_stocks
        self._rebalance_days = rebalance_days
        self._initial_cash = initial_cash
        self._fees = FeeModel(commission_rate, stamp_duty_rate)
        self._slippage_pct = slippage_pct
        self._walk_forward = walk_forward
        self._train_window = train_window
        self._next_order_id = 1

    def run(
        self,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> RotationResult:
        """执行轮动回测。

        Args:
            start_date: 回测起始日（None = 数据首日）。
            end_date:   回测结束日（None = 数据末日）。

        Returns:
            RotationResult。
        """
        panel = self._panel.copy()
        if panel.empty or "date" not in panel.columns:
            return self._empty_result()

        # 确保日期列为 datetime 类型
        panel["date"] = pd.to_datetime(panel["date"])

        dates = sorted(panel["date"].unique())
        if len(dates) == 0:
            return self._empty_result()

        actual_start = pd.Timestamp(start_date) if start_date else dates[0]
        actual_end = pd.Timestamp(end_date) if end_date else dates[-1]

        # 过滤日期范围
        dates = [d for d in dates if actual_start <= d <= actual_end]
        if not dates:
            return self._empty_result()

        portfolio = Portfolio.create(self._initial_cash)
        equity_records: list[dict[str, object]] = []
        n_rebalances = 0
        bar_count = 0

        # 预构建日期→收盘价映射
        price_lookup = self._build_price_lookup(panel)

        for date_val in dates:
            day_data = panel[panel["date"] == date_val]
            if day_data.empty:
                continue

            # 1. 更新所有持仓市值
            for sym_str in list(portfolio.positions.keys()):
                price = self._get_price(price_lookup, sym_str, date_val)
                if price > 0:
                    portfolio.update_market_price(Symbol(sym_str), price)

            # 2. 拍摄快照
            ts = pd.Timestamp(date_val)
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=_SHANGHAI)
            portfolio.snapshot(ts.to_pydatetime())
            equity_records.append({"date": date_val, "equity": portfolio.current_equity})

            # 3. 再平衡检查
            bar_count += 1
            if bar_count % self._rebalance_days != 0:
                continue

            # 打分：walk-forward 或预训练模式
            if self._walk_forward:
                scores = self._walk_forward_score(panel, dates, bar_count, date_val)
            else:
                hist_panel = panel[panel["date"] <= date_val]
                scores = self._trainer.score(hist_panel, top_n=self._n_stocks)  # type: ignore[union-attr]

            if not scores:
                continue

            top_symbols = {s.symbol for s in scores}
            held_symbols = {
                str(s) for s in portfolio.positions if portfolio.positions[s].quantity > 0
            }

            # 卖出不在 Top-N 的
            to_sell: set[str] = held_symbols - top_symbols
            for sym_s in sorted(to_sell):
                price = self._get_price(price_lookup, sym_s, date_val)
                if price <= 0:
                    continue
                pos = portfolio.get_position(Symbol(sym_s))
                if pos.quantity > 0:
                    self._execute_sell(portfolio, Symbol(sym_s), price, ts, pos.quantity)

            # 买入新进 Top-N（等权）
            current_symbols = {
                str(s) for s in portfolio.positions if portfolio.positions[s].quantity > 0
            }
            to_buy: set[str] = top_symbols - current_symbols
            if to_buy:
                n_to_buy = len(to_buy)

                for sym_s in sorted(to_buy):
                    # 每次买入后重新计算单股预算
                    budget = portfolio.cash / n_to_buy
                    price = self._get_price(price_lookup, sym_s, date_val)
                    if price <= 0:
                        continue
                    fill_price = price * (1 + self._slippage_pct)
                    qty = self._calc_quantity(budget, fill_price)
                    if qty >= _HUNDRED:
                        self._execute_buy(portfolio, Symbol(sym_s), fill_price, ts, qty)

            n_rebalances += 1

        # 最终市值更新 + 快照
        for sym_str in list(portfolio.positions.keys()):
            price = self._get_price(price_lookup, sym_str, dates[-1])
            if price > 0:
                portfolio.update_market_price(Symbol(sym_str), price)

        # 计算指标
        equity_df = pd.DataFrame(equity_records)
        metrics = self._calc_metrics(equity_df, portfolio)

        config = BacktestConfig(
            symbol=Symbol("PORTFOLIO"),
            start_date=actual_start.date() if hasattr(actual_start, "date") else actual_start,
            end_date=actual_end.date() if hasattr(actual_end, "date") else actual_end,
            symbols=tuple(Symbol(s) for s in self._get_all_symbols()),
            initial_cash=self._initial_cash,
            strategy_name="MLTopN Rotation",
            strategy_params={
                "n_stocks": self._n_stocks,
                "rebalance_days": self._rebalance_days,
            },
        )

        bt_result = BacktestResult(
            config=config,
            portfolio=portfolio,
            bars_processed=bar_count,
        )

        return RotationResult(
            backtest_result=bt_result,
            total_return=float(metrics["total_return"]),
            annual_return=float(metrics["annual_return"]),
            max_drawdown=float(metrics["max_drawdown"]),
            sharpe_ratio=float(metrics["sharpe_ratio"]),
            n_rebalances=n_rebalances,
            n_trades=len(portfolio.trades),
            grade=str(metrics["grade"]),
            final_equity=portfolio.current_equity,
            equity_curve=equity_df,
        )

    def _walk_forward_score(
        self,
        panel: pd.DataFrame,
        dates: list[pd.Timestamp],
        bar_count: int,
        date_val: pd.Timestamp,
    ) -> list[StockScore]:
        """Walk-forward 模式：用窗口内数据训练新模型并打分。"""
        # 确定训练窗口的起始日期
        window_start_idx = max(0, bar_count - self._train_window)
        window_start = dates[window_start_idx]

        train_panel = panel[(panel["date"] >= window_start) & (panel["date"] <= date_val)]
        if train_panel.empty:
            return []

        cfg = self._trainer.config if self._trainer else None
        if cfg is None:
            from qs.ml.types import MLConfig

            cfg = MLConfig()

        trainer = CrossSectionalTrainer(cfg)
        try:
            trainer.train(train_panel)
        except (ValueError, RuntimeError):
            return []

        return trainer.score(train_panel, top_n=self._n_stocks)

    def _execute_sell(
        self,
        portfolio: Portfolio,
        symbol: Symbol,
        price: float,
        timestamp: pd.Timestamp,
        quantity: int,
    ) -> None:
        """执行卖出。"""
        fill_price = price * (1 - self._slippage_pct)
        fee_result = self._fees.calculate(fill_price, quantity, "sell")
        trade = Trade(
            order_id=self._next_order_id,
            timestamp=self._to_datetime(timestamp),
            symbol=symbol,
            side="sell",
            price=fill_price,
            quantity=quantity,
            commission=fee_result.commission,
            stamp_duty=fee_result.stamp_duty,
        )
        self._next_order_id += 1
        portfolio.apply_trade(trade)

    def _execute_buy(
        self,
        portfolio: Portfolio,
        symbol: Symbol,
        price: float,
        timestamp: pd.Timestamp,
        quantity: int,
    ) -> None:
        """执行买入。"""
        fee_result = self._fees.calculate(price, quantity, "buy")
        trade = Trade(
            order_id=self._next_order_id,
            timestamp=self._to_datetime(timestamp),
            symbol=symbol,
            side="buy",
            price=price,
            quantity=quantity,
            commission=fee_result.commission,
            stamp_duty=fee_result.stamp_duty,
        )
        self._next_order_id += 1
        portfolio.apply_trade(trade)

    @staticmethod
    def _to_datetime(ts: pd.Timestamp) -> datetime:
        """Timestamp 转换为 datetime。"""
        if hasattr(ts, "to_pydatetime"):
            return ts.to_pydatetime()
        return ts  # type: ignore[return-value]

    def _calc_quantity(self, budget: float, price: float) -> int:
        """计算可买股数（向下取整到 100）。"""
        if price <= 0:
            return 0
        available = budget * 0.995  # 预留手续费
        max_qty = int(available / price)
        return (max_qty // _HUNDRED) * _HUNDRED

    def _build_price_lookup(self, panel: pd.DataFrame) -> dict[str, dict[object, float]]:
        """构建 symbol→{date→close} 映射。"""
        if "close" not in panel.columns:
            return {}
        lookup: dict[str, dict[object, float]] = {}
        for sym_str in panel["symbol"].unique():
            sym_data = panel[panel["symbol"] == sym_str][["date", "close"]]
            lookup[str(sym_str)] = dict(zip(sym_data["date"], sym_data["close"], strict=False))
        return lookup

    def _get_price(
        self,
        lookup: dict[str, dict[object, float]],
        symbol: str,
        date_val: object,
    ) -> float:
        """从 lookup 获取某标的某日收盘价。"""
        sym_lookup = lookup.get(symbol)
        if sym_lookup is None:
            return 0.0
        return float(sym_lookup.get(date_val, 0.0))

    def _get_all_symbols(self) -> list[str]:
        """获取面板中所有标的。"""
        if "symbol" in self._panel.columns:
            return sorted(self._panel["symbol"].unique().tolist())
        return []

    def _calc_metrics(
        self,
        equity_df: pd.DataFrame,
        portfolio: Portfolio,
    ) -> dict[str, float | str]:
        """计算回测指标。"""
        if equity_df.empty:
            return {
                "total_return": 0.0,
                "annual_return": 0.0,
                "max_drawdown": 0.0,
                "sharpe_ratio": 0.0,
                "grade": "D",
            }

        equities = np.asarray(equity_df["equity"].values, dtype=float)
        total_return = float((equities[-1] / self._initial_cash) - 1.0)

        # 年化收益
        n_days = len(equities)
        years = n_days / _TRADING_DAYS_PER_YEAR if n_days > 0 else 1.0
        annual_return = float((1.0 + total_return) ** (1.0 / years) - 1.0) if years > 0 else 0.0

        # 最大回撤
        peak = np.maximum.accumulate(equities)
        drawdowns = (peak - equities) / peak
        max_drawdown = float(np.max(drawdowns)) if len(drawdowns) > 0 else 0.0

        # 夏普比率（日收益率，年化）
        if len(equities) > 1:
            daily_returns = np.diff(equities) / equities[:-1]
            mean_ret = float(np.mean(daily_returns))
            std_ret = float(np.std(daily_returns))
            risk_free_daily = 0.03 / _TRADING_DAYS_PER_YEAR
            if std_ret > 0:
                sharpe = (mean_ret - risk_free_daily) / std_ret * np.sqrt(_TRADING_DAYS_PER_YEAR)
            else:
                sharpe = 0.0
        else:
            sharpe = 0.0

        # 评级
        grade = self._grade(total_return, max_drawdown, sharpe)

        return {
            "total_return": total_return,
            "annual_return": annual_return,
            "max_drawdown": max_drawdown,
            "sharpe_ratio": sharpe,
            "grade": grade,
        }

    @staticmethod
    def _grade(total_return: float, max_drawdown: float, sharpe: float) -> str:
        """策略评级。"""
        if total_return > 0.15 and sharpe > 1.5 and max_drawdown < 0.10:
            return "A"
        if total_return > 0.08 and sharpe > 0.8 and max_drawdown < 0.20:
            return "B"
        if total_return > 0:
            return "C"
        return "D"

    def _empty_result(self) -> RotationResult:
        """空结果。"""
        config = BacktestConfig(
            symbol=Symbol("EMPTY"),
            start_date=date(2020, 1, 1),
            end_date=date(2020, 1, 1),
            initial_cash=self._initial_cash,
        )
        portfolio = Portfolio.create(self._initial_cash)
        return RotationResult(
            backtest_result=BacktestResult(
                config=config,
                portfolio=portfolio,
                bars_processed=0,
            ),
            total_return=0.0,
            annual_return=0.0,
            max_drawdown=0.0,
            sharpe_ratio=0.0,
            n_rebalances=0,
            n_trades=0,
            grade="D",
            final_equity=self._initial_cash,
            equity_curve=pd.DataFrame(columns=["date", "equity"]),
        )
