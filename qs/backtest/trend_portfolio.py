"""右侧趋势组合回测器。

与通用 BacktestEngine 的区别：
    1. 信号在收盘后生成，统一在下一交易日开盘执行，避免未来函数
    2. 支持分批建仓、加仓、减仓、清仓
    3. 组合层面限制最多持仓数、总仓位和单只上限
    4. 回测规则与每日信号共用 TrendAnalyzer

依赖约束（architecture §5）：
    backtest 可依赖所有领域模块，不可依赖 execution / reporting。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from qs.broker.fees import FeeModel
from qs.market.frames import load_adjusted_frame
from qs.market.market_regime import RegimeOverlay
from qs.strategy.builtin.trend_follow import (
    ACTION_ADD,
    ACTION_ENTRY,
    ACTION_EXIT,
    ACTION_REDUCE,
    TrendAnalyzer,
    TrendConfig,
    TrendPosition,
)

__all__ = [
    "TrendBacktestConfig",
    "TrendBacktestResult",
    "TrendPortfolioBacktester",
    "TradeRecord",
]

_HUNDRED = 100
_TRADING_DAYS = 242
_EXPOSURE_BY_REGIME: dict[str, float] = {
    "bullish": 0.80,
    "ranging": 0.50,
    "bearish": 0.20,
}


@dataclass(frozen=True)
class TrendBacktestConfig:
    """回测配置。"""

    symbols: tuple[str, ...]
    start: str
    end: str
    initial_cash: float = 100_000.0
    index_symbol: str = "510300"
    slippage_rate: float = 0.001
    commission_rate: float = 0.0003
    stamp_duty_rate: float = 0.001
    trend: TrendConfig = field(default_factory=TrendConfig)


@dataclass(frozen=True)
class TradeRecord:
    """一笔成交记录。"""

    date: str
    symbol: str
    side: str
    price: float
    quantity: int
    reason: str
    pnl: float | None = None
    holding_days: int | None = None


@dataclass
class TrendBacktestResult:
    """回测结果。"""

    equity_curve: pd.DataFrame
    trades: list[TradeRecord]
    metrics: dict[str, float]
    benchmark_curve: pd.DataFrame
    benchmark_metrics: dict[str, dict[str, float]]


@dataclass
class _Order:
    """待执行订单。"""

    symbol: str
    side: str
    quantity: int
    reason: str
    stop_distance: float = 0.0
    is_entry: bool = False


class TrendPortfolioBacktester:
    """右侧趋势组合回测器。"""

    def __init__(self, config: TrendBacktestConfig, data_dir: Path | None = None) -> None:
        self._config = config
        self._data_dir = data_dir or Path("data/raw")
        self._analyzer = TrendAnalyzer(config.trend)
        self._fees = FeeModel(
            commission_rate=config.commission_rate,
            stamp_duty_rate=config.stamp_duty_rate,
        )

    def run(self) -> TrendBacktestResult:
        """执行回测。"""
        cfg = self._config
        frames, date_index = self._load_frames()
        start = pd.Timestamp(cfg.start)
        end = pd.Timestamp(cfg.end)
        all_dates = sorted({d for df in frames.values() for d in df["date"] if start <= d <= end})
        if not all_dates:
            raise ValueError("回测区间内没有数据")

        overlay = self._build_regime_overlay(frames)
        cash = cfg.initial_cash
        positions: dict[str, TrendPosition] = {}
        pending: dict[str, _Order] = {}
        last_close: dict[str, float] = {}
        trades: list[TradeRecord] = []
        equity_rows: list[dict[str, float | str]] = []

        for current in all_dates:
            date_str = current.strftime("%Y-%m-%d")
            today = {
                sym: date_index[sym][current]
                for sym in self._config.symbols
                if current in date_index[sym]
            }

            # 1) 开盘执行昨日收盘产生的订单
            for sym in today:
                order = pending.pop(sym, None)
                if order is None:
                    continue
                bar = frames[sym].iloc[today[sym]]
                trade, cash = self._execute(order, bar, date_str, positions, cash)
                if trade is not None:
                    trades.append(trade)

            # 2) 收盘评估，产生明日订单
            regime = overlay.regime_at(date_str).value
            entry_candidates: list[tuple[str, float, float, str, float, float]] = []
            for sym, idx in today.items():
                if sym in pending:
                    continue
                df = frames[sym]
                bar = df.iloc[idx]
                last_close[sym] = float(bar["close"])
                decision = self._analyzer.evaluate(df, idx, positions.get(sym), regime)
                if decision.action == ACTION_ENTRY:
                    entry_candidates.append(
                        (
                            sym,
                            float(bar["close"]),
                            decision.stop_distance,
                            decision.reason,
                            decision.score,
                            decision.volume_ratio,
                        )
                    )
                elif decision.action == ACTION_EXIT:
                    pos = positions[sym]
                    pending[sym] = _Order(sym, "sell", pos.quantity, decision.reason)
                elif decision.action == ACTION_REDUCE:
                    pos = positions[sym]
                    qty = (pos.quantity // 2 // _HUNDRED) * _HUNDRED
                    if qty < _HUNDRED:
                        qty = pos.quantity
                    pending[sym] = _Order(sym, "sell", qty, decision.reason)
                elif decision.action == ACTION_ADD:
                    pos = positions[sym]
                    equity = cash + self._market_value(positions, last_close)
                    qty = self._analyzer.size_add(equity, float(bar["close"]), pos)
                    if qty >= _HUNDRED:
                        pending[sym] = _Order(sym, "buy", qty, decision.reason)

            # 3) 组合层面：排名 + 仓位约束，生成明日建仓订单
            equity = cash + self._market_value(positions, last_close)
            self._queue_entries(entry_candidates, positions, last_close, pending, equity, regime)

            # 4) 收盘记账
            market_value = self._market_value(positions, last_close)
            equity = cash + market_value
            equity_rows.append(
                {
                    "date": date_str,
                    "equity": equity,
                    "cash": cash,
                    "market_value": market_value,
                    "exposure": market_value / equity if equity > 0 else 0.0,
                }
            )

        equity_curve = pd.DataFrame(equity_rows)
        metrics = _calc_metrics(equity_curve, trades, cfg.initial_cash)
        benchmark_curve = self._build_benchmark(frames, equity_curve["date"].tolist())
        benchmark_metrics = _benchmark_metrics(benchmark_curve, cfg.initial_cash)
        return TrendBacktestResult(
            equity_curve=equity_curve,
            trades=trades,
            metrics=metrics,
            benchmark_curve=benchmark_curve,
            benchmark_metrics=benchmark_metrics,
        )

    # ── 数据与市场状态 ──

    def _load_frames(self) -> tuple[dict[str, pd.DataFrame], dict[str, dict[pd.Timestamp, int]]]:
        frames: dict[str, pd.DataFrame] = {}
        date_index: dict[str, dict[pd.Timestamp, int]] = {}
        for sym in (*self._config.symbols, self._config.index_symbol):
            path = self._data_dir / f"{sym}_day.parquet"
            if not path.exists():
                raise FileNotFoundError(f"缺少数据：{path}，请先运行 qs download")
            raw = load_adjusted_frame(path)
            prepared = self._analyzer.prepare(raw)
            frames[sym] = prepared
            date_index[sym] = {pd.Timestamp(date): i for i, date in enumerate(prepared["date"])}
        return frames, date_index

    def _build_regime_overlay(self, frames: dict[str, pd.DataFrame]) -> RegimeOverlay:
        index_df = frames[self._config.index_symbol]
        closes = pd.Series(index_df["close"].to_numpy(), index=pd.to_datetime(index_df["date"]))
        return RegimeOverlay(closes)

    # ── 订单执行 ──

    def _execute(
        self,
        order: _Order,
        bar: pd.Series,
        date_str: str,
        positions: dict[str, TrendPosition],
        cash: float,
    ) -> tuple[TradeRecord | None, float]:
        if order.side == "buy":
            return self._execute_buy(order, bar, date_str, positions, cash)
        return self._execute_sell(order, bar, date_str, positions, cash)

    def _execute_buy(
        self,
        order: _Order,
        bar: pd.Series,
        date_str: str,
        positions: dict[str, TrendPosition],
        cash: float,
    ) -> tuple[TradeRecord | None, float]:
        fill = float(bar["open"]) * (1.0 + self._config.slippage_rate)
        qty = self._max_affordable(fill, order.quantity, cash)
        if qty < _HUNDRED:
            return None, cash

        amount = fill * qty
        fee = self._fees.calculate(fill, qty, "buy").commission
        cash -= amount + fee
        pos = positions.get(order.symbol)
        if order.is_entry or pos is None:
            positions[order.symbol] = TrendPosition(
                entry_price=fill,
                entry_date=date_str,
                quantity=qty,
                initial_quantity=qty,
                initial_stop_distance=order.stop_distance,
                stop_price=fill - order.stop_distance,
                avg_cost=fill,
                highest_high=float(bar["high"]),
            )
        else:
            total_cost = pos.avg_cost * pos.quantity + amount
            pos.quantity += qty
            pos.avg_cost = total_cost / pos.quantity
            pos.stop_price = max(pos.stop_price, pos.entry_price)
        return (
            TradeRecord(date_str, order.symbol, "buy", fill, qty, order.reason),
            cash,
        )

    def _execute_sell(
        self,
        order: _Order,
        bar: pd.Series,
        date_str: str,
        positions: dict[str, TrendPosition],
        cash: float,
    ) -> tuple[TradeRecord | None, float]:
        pos = positions.get(order.symbol)
        if pos is None:
            return None, cash
        fill = float(bar["open"]) * (1.0 - self._config.slippage_rate)
        qty = min(order.quantity, pos.quantity)
        qty = (qty // _HUNDRED) * _HUNDRED
        if qty < _HUNDRED:
            return None, cash

        amount = fill * qty
        fees = self._fees.calculate(fill, qty, "sell")
        cash += amount - fees.commission - fees.stamp_duty
        pnl = (fill - pos.avg_cost) * qty - fees.commission - fees.stamp_duty
        holding_days = (pd.Timestamp(date_str) - pd.Timestamp(pos.entry_date)).days
        pos.quantity -= qty
        if pos.quantity <= 0:
            positions.pop(order.symbol, None)
        return (
            TradeRecord(
                date_str,
                order.symbol,
                "sell",
                fill,
                qty,
                order.reason,
                pnl,
                holding_days,
            ),
            cash,
        )

    def _max_affordable(self, fill: float, requested: int, cash: float) -> int:
        if fill <= 0 or cash <= 0:
            return 0
        max_qty = int(cash / (fill * (1.0 + self._config.commission_rate)) / _HUNDRED) * _HUNDRED
        qty = min(requested, max_qty)
        while qty >= _HUNDRED:
            amount = fill * qty
            fee = self._fees.calculate(fill, qty, "buy").commission
            if amount + fee <= cash:
                return qty
            qty -= _HUNDRED
        return 0

    # ── 组合约束 ──

    def _queue_entries(
        self,
        candidates: list[tuple[str, float, float, str, float, float]],
        positions: dict[str, TrendPosition],
        last_close: dict[str, float],
        pending: dict[str, _Order],
        equity: float,
        regime: str,
    ) -> None:
        cfg = self._config.trend
        slots = cfg.max_positions - len(positions)
        if slots <= 0 or not candidates:
            return
        cap_pct = _EXPOSURE_BY_REGIME.get(regime, 0.50)
        exposure = self._market_value(positions, last_close)
        cap_value = equity * cap_pct
        # 按 20 日涨幅排序，量比作次级排序，优先买最强的突破
        ranked = sorted(candidates, key=lambda item: (item[4], item[5]), reverse=True)
        for sym, price, stop_distance, reason, _score, _volume_ratio in ranked:
            if slots <= 0:
                break
            qty = self._analyzer.size_entry(equity, price, stop_distance)
            if qty < _HUNDRED:
                continue
            value = qty * price
            if exposure + value > cap_value:
                continue
            pending[sym] = _Order(sym, "buy", qty, reason, stop_distance, is_entry=True)
            exposure += value
            slots -= 1

    @staticmethod
    def _market_value(positions: dict[str, TrendPosition], last_close: dict[str, float]) -> float:
        return sum(
            pos.quantity * last_close.get(sym, pos.entry_price) for sym, pos in positions.items()
        )

    # ── 基准 ──

    def _build_benchmark(self, frames: dict[str, pd.DataFrame], dates: list[str]) -> pd.DataFrame:
        idx = pd.to_datetime(pd.Series(dates))
        rows: dict[str, pd.Series] = {}
        for sym in self._config.symbols:
            series = pd.Series(
                frames[sym]["close"].to_numpy(), index=pd.to_datetime(frames[sym]["date"])
            )
            aligned = series.reindex(idx, method="ffill")
            first_valid = aligned.first_valid_index()
            if first_valid is None:
                continue
            base = float(aligned.loc[first_valid])
            rows[sym] = aligned / base
        equal_weight = pd.DataFrame(rows).mean(axis=1).to_numpy()

        index_df = frames[self._config.index_symbol]
        index_series = pd.Series(
            index_df["close"].to_numpy(), index=pd.to_datetime(index_df["date"])
        )
        index_aligned = index_series.reindex(idx, method="ffill")
        index_base = float(index_aligned.dropna().iloc[0])
        index_norm = (index_aligned / index_base).to_numpy()

        return pd.DataFrame(
            {
                "date": dates,
                "equal_weight": equal_weight,
                "index": index_norm,
            }
        )


def _calc_metrics(
    equity_curve: pd.DataFrame, trades: list[TradeRecord], initial_cash: float
) -> dict[str, float]:
    """计算策略指标。"""
    equity = equity_curve["equity"].astype(float)
    if equity.empty:
        return {}
    total_return = float(equity.iloc[-1] / initial_cash - 1.0)
    days = max(len(equity), 1)
    annual = (
        float((1.0 + total_return) ** (_TRADING_DAYS / days) - 1.0) if total_return > -1 else -1.0
    )
    drawdown = equity / equity.cummax() - 1.0
    daily_ret = equity.pct_change().dropna()
    sharpe = (
        float(daily_ret.mean() / daily_ret.std() * (_TRADING_DAYS**0.5))
        if daily_ret.std() > 0
        else 0.0
    )

    sells = [t for t in trades if t.side == "sell" and t.pnl is not None]
    wins = [t.pnl for t in sells if t.pnl is not None and t.pnl > 0]
    losses = [t.pnl for t in sells if t.pnl is not None and t.pnl <= 0]
    win_rate = len(wins) / len(sells) if sells else 0.0
    profit_factor = sum(wins) / abs(sum(losses)) if losses and sum(losses) != 0 else 0.0
    avg_holding = float(sum(t.holding_days or 0 for t in sells) / len(sells)) if sells else 0.0
    return {
        "final_equity": float(equity.iloc[-1]),
        "total_return": total_return,
        "annual_return": annual,
        "max_drawdown": float(drawdown.min()),
        "sharpe": sharpe,
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "n_sells": float(len(sells)),
        "avg_win": float(sum(wins) / len(wins)) if wins else 0.0,
        "avg_loss": float(sum(losses) / len(losses)) if losses else 0.0,
        "avg_holding_days": avg_holding,
        "avg_exposure": float(equity_curve["exposure"].mean()),
    }


def _benchmark_metrics(curve: pd.DataFrame, initial_cash: float) -> dict[str, dict[str, float]]:
    """计算基准指标。"""
    result: dict[str, dict[str, float]] = {}
    for name in ("equal_weight", "index"):
        series = curve[name].astype(float).dropna()
        if series.empty:
            continue
        total = float(series.iloc[-1] / series.iloc[0] - 1.0)
        equity = series * initial_cash
        dd = equity / equity.cummax() - 1.0
        result[name] = {
            "total_return": total,
            "max_drawdown": float(dd.min()),
        }
    return result
