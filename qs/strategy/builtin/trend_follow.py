"""右侧趋势跟随策略 — 建仓/加仓/减仓/清仓完整生命周期。

核心规则：
    1. 周线收盘 > 20 周均线，日线 MA20 > MA60 且 MA60 向上
    2. 收盘突破前 20 日最高价 + 成交量 ≥ 20 日均量 × 1.5 → 建仓
    3. 浮盈 ≥ 1R 且再次放量突破 → 加仓首仓的 50%
    4. 连续 2 日跌破 MA20 → 减仓一半
    5. 跌破 MA60 / 移动止损 / 大盘转熊破 MA20 → 清仓
    6. 仓位按 ATR 风险预算计算，单笔风险 = 总权益 × risk_per_trade

本模块只做"信号与仓位建议"，不负责撮合、现金和回测循环。
回测与每日信号共用这里的规则，避免两套逻辑。

依赖约束（architecture §5）：
    strategy 可依赖 commons + market + portfolio（只读），不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

__all__ = [
    "DEFAULT_UNIVERSE",
    "TrendConfig",
    "TrendDecision",
    "TrendPosition",
    "TrendAnalyzer",
    "ACTION_ADD",
    "ACTION_ENTRY",
    "ACTION_EXIT",
    "ACTION_HOLD",
    "ACTION_NONE",
    "ACTION_REDUCE",
]

# 用户指定的右侧趋势交易标的池
DEFAULT_UNIVERSE: tuple[str, ...] = (
    "159740",
    "159851",
    "159869",
    "516160",
    "515880",
    "518880",
    "561100",
    "000592",
    "600601",
    "600021",
    "000547",
    "600410",
)

ACTION_ENTRY = "entry"
ACTION_ADD = "add"
ACTION_REDUCE = "reduce"
ACTION_EXIT = "exit"
ACTION_HOLD = "hold"
ACTION_NONE = "none"

_HUNDRED = 100


@dataclass(frozen=True)
class TrendConfig:
    """右侧趋势策略参数。"""

    ma_fast: int = 20
    ma_slow: int = 60
    ma_slow_slope_lookback: int = 20
    breakout_period: int = 20
    atr_period: int = 14
    volume_ma_period: int = 20
    volume_ratio: float = 1.5
    weekly_ma_period: int = 20
    max_stop_pct: float = 0.10
    trail_atr_mult: float = 3.0
    risk_per_trade: float = 0.005
    initial_position_cap: float = 0.15
    max_position_pct: float = 0.25
    add_fraction: float = 0.5
    max_positions: int = 5


@dataclass
class TrendPosition:
    """单只标的的持仓状态（策略内部使用）。"""

    entry_price: float
    entry_date: str
    quantity: int
    initial_quantity: int
    initial_stop_distance: float
    stop_price: float
    avg_cost: float
    highest_high: float
    added: bool = False
    reduced: bool = False
    below_ma20_count: int = 0


@dataclass(frozen=True)
class TrendDecision:
    """单只标的在某一天的决策。"""

    action: str
    reason: str
    stop_price: float
    stop_distance: float
    score: float
    volume_ratio: float


class TrendAnalyzer:
    """右侧趋势规则分析器。

    使用方式::

        analyzer = TrendAnalyzer(TrendConfig())
        df = analyzer.prepare(raw_df)
        decision = analyzer.evaluate(df, len(df) - 1, position=None, regime="bullish")
    """

    def __init__(self, config: TrendConfig | None = None) -> None:
        self._config = config or TrendConfig()

    @property
    def config(self) -> TrendConfig:
        """当前配置。"""
        return self._config

    def prepare(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算策略所需的全部指标，返回新的 DataFrame。

        Args:
            df: 含 date/open/high/low/close/volume 的日线数据，按日期升序。

        Returns:
            追加了 ma_fast/ma_slow/atr/breakout/量比/周线均线等列的 DataFrame。
        """
        cfg = self._config
        out = df.sort_values("date").reset_index(drop=True).copy()
        close = out["close"].astype(float)
        high = out["high"].astype(float)
        low = out["low"].astype(float)
        volume = out["volume"].astype(float)

        out["ma_fast"] = close.rolling(cfg.ma_fast).mean()
        out["ma_slow"] = close.rolling(cfg.ma_slow).mean()
        out["ma_slow_slope"] = out["ma_slow"] - out["ma_slow"].shift(cfg.ma_slow_slope_lookback)

        out["high_breakout"] = high.rolling(cfg.breakout_period).max().shift(1)
        out["vol_ma"] = volume.rolling(cfg.volume_ma_period).mean()
        out["volume_ratio"] = volume / out["vol_ma"]

        prev_close = close.shift(1)
        true_range = pd.concat(
            [(high - low), (high - prev_close).abs(), (low - prev_close).abs()],
            axis=1,
        ).max(axis=1)
        out["atr"] = true_range.rolling(cfg.atr_period).mean()

        out["ret20"] = close / close.shift(20) - 1.0

        dates = pd.to_datetime(out["date"])
        weekly_close = pd.Series(close.to_numpy(), index=dates).resample("W-FRI").last()
        weekly_ma = weekly_close.dropna().rolling(cfg.weekly_ma_period).mean().shift(1)
        out["weekly_ma"] = weekly_ma.reindex(dates, method="ffill").to_numpy()

        return out

    def evaluate(
        self,
        df: pd.DataFrame,
        idx: int,
        position: TrendPosition | None,
        regime: str,
    ) -> TrendDecision:
        """评估某一天的决策。

        Args:
            df: 已经过 prepare() 的 DataFrame。
            idx: 当前行索引。
            position: 当前持仓；空仓传 None。
            regime: 大盘状态（bullish / ranging / bearish）。

        Returns:
            TrendDecision。数据不足时返回 ACTION_NONE。
        """
        row = df.iloc[idx]
        required = ("ma_fast", "ma_slow", "ma_slow_slope", "high_breakout", "atr")
        if any(pd.isna(row[c]) for c in required):
            return self._none()

        if position is None:
            return self._evaluate_entry(row, regime)
        return self._evaluate_holding(row, position, regime)

    def size_entry(self, equity: float, price: float, stop_distance: float) -> int:
        """计算首仓数量（100 整数倍）。

        首仓风险 = equity × risk_per_trade；同时受单只 15% 上限约束。
        """
        cfg = self._config
        if equity <= 0 or price <= 0 or stop_distance <= 0:
            return 0
        risk_amount = equity * cfg.risk_per_trade
        qty_by_risk = int(risk_amount / stop_distance)
        qty_by_cap = int(equity * cfg.initial_position_cap / price)
        qty = min(qty_by_risk, qty_by_cap)
        return (qty // _HUNDRED) * _HUNDRED

    def size_add(self, equity: float, price: float, position: TrendPosition) -> int:
        """计算加仓数量：首仓的 add_fraction，且加仓后不超过单只上限。"""
        cfg = self._config
        if equity <= 0 or price <= 0:
            return 0
        requested = int(position.initial_quantity * cfg.add_fraction)
        max_value = equity * cfg.max_position_pct - price * position.quantity
        qty_by_cap = int(max_value / price) if max_value > 0 else 0
        qty = min(requested, qty_by_cap)
        return (qty // _HUNDRED) * _HUNDRED

    def stop_distance(self, price: float, atr: float) -> float:
        """初始止损距离 = min(2×ATR, 10%×价格)。"""
        return min(2.0 * atr, self._config.max_stop_pct * price)

    # ── 内部规则 ──

    def _evaluate_entry(self, row: pd.Series, regime: str) -> TrendDecision:
        cfg = self._config
        if regime == "bearish":
            return self._none()

        close = float(row["close"])
        ma_fast = float(row["ma_fast"])
        ma_slow = float(row["ma_slow"])
        weekly_ma = float(row["weekly_ma"]) if not pd.isna(row["weekly_ma"]) else None
        if weekly_ma is None:
            return self._none()

        trend_ok = (
            close > weekly_ma and close > ma_fast > ma_slow and float(row["ma_slow_slope"]) > 0
        )
        if not trend_ok:
            return self._none()

        breakout = float(row["high_breakout"])
        if close <= breakout:
            return self._none()

        volume_ratio = float(row["volume_ratio"])
        if pd.isna(volume_ratio) or volume_ratio < cfg.volume_ratio:
            return self._none()

        atr = float(row["atr"])
        stop_dist = self.stop_distance(close, atr)
        if stop_dist <= 0:
            return self._none()

        reason = (
            f"右侧突破：收盘 {close:.2f} > 前{cfg.breakout_period}日高点 {breakout:.2f}，"
            f"量比 {volume_ratio:.1f}，MA{cfg.ma_fast}/{cfg.ma_slow} 多头且周线向上"
        )
        return TrendDecision(
            action=ACTION_ENTRY,
            reason=reason,
            stop_price=close - stop_dist,
            stop_distance=stop_dist,
            score=float(row["ret20"]) if not pd.isna(row["ret20"]) else 0.0,
            volume_ratio=volume_ratio,
        )

    def _evaluate_holding(
        self, row: pd.Series, position: TrendPosition, regime: str
    ) -> TrendDecision:
        cfg = self._config
        close = float(row["close"])
        ma_fast = float(row["ma_fast"])
        ma_slow = float(row["ma_slow"])
        atr = float(row["atr"])

        position.highest_high = max(position.highest_high, float(row["high"]))

        one_r = position.entry_price + position.initial_stop_distance
        two_r = position.entry_price + 2.0 * position.initial_stop_distance
        if close >= one_r:
            position.stop_price = max(position.stop_price, position.entry_price)
        if close >= two_r:
            position.stop_price = max(
                position.stop_price,
                position.highest_high - cfg.trail_atr_mult * atr,
            )

        if close < ma_fast:
            position.below_ma20_count += 1
        else:
            position.below_ma20_count = 0

        score = float(row["ret20"]) if not pd.isna(row["ret20"]) else 0.0
        volume_ratio = float(row["volume_ratio"]) if not pd.isna(row["volume_ratio"]) else 0.0

        if close < position.stop_price:
            return self._decision(
                ACTION_EXIT,
                f"触发止损：收盘 {close:.2f} < 止损线 {position.stop_price:.2f}",
                position,
                score,
                volume_ratio,
            )
        if close < ma_slow:
            return self._decision(
                ACTION_EXIT,
                f"跌破 MA{cfg.ma_slow}：收盘 {close:.2f} < {ma_slow:.2f}",
                position,
                score,
                volume_ratio,
            )
        if regime == "bearish" and close < ma_fast:
            return self._decision(
                ACTION_EXIT,
                "大盘转熊且收盘跌破 MA20",
                position,
                score,
                volume_ratio,
            )

        if position.below_ma20_count >= 2 and not position.reduced:
            position.reduced = True
            return self._decision(
                ACTION_REDUCE,
                f"连续 2 日跌破 MA{cfg.ma_fast}，减仓一半",
                position,
                score,
                volume_ratio,
            )

        breakout = float(row["high_breakout"])
        if (
            not position.added
            and close >= one_r
            and close > breakout
            and volume_ratio >= cfg.volume_ratio
        ):
            position.added = True
            position.stop_price = max(position.stop_price, position.entry_price)
            return self._decision(
                ACTION_ADD,
                f"浮盈达 1R 且再次放量突破 {breakout:.2f}，加仓首仓的 50%",
                position,
                score,
                volume_ratio,
            )

        return self._decision(ACTION_HOLD, "趋势未破，继续持有", position, score, volume_ratio)

    def _decision(
        self,
        action: str,
        reason: str,
        position: TrendPosition,
        score: float,
        volume_ratio: float,
    ) -> TrendDecision:
        return TrendDecision(
            action=action,
            reason=reason,
            stop_price=position.stop_price,
            stop_distance=position.initial_stop_distance,
            score=score,
            volume_ratio=volume_ratio,
        )

    @staticmethod
    def _none() -> TrendDecision:
        return TrendDecision(
            action=ACTION_NONE,
            reason="",
            stop_price=0.0,
            stop_distance=0.0,
            score=0.0,
            volume_ratio=0.0,
        )
