"""潜力分 — 0~100 分，衡量当前形态继续走强的可能性。

这只是把趋势、突破、量能、动量、位置合成一个可排序的分数，
不是收益预测，也不能保证未来上涨。分数越高，说明当前形态越强。

依赖约束（architecture §5）：
    signal 可依赖 commons + market + strategy + risk + storage + factor + ml。
"""

from __future__ import annotations

import pandas as pd

__all__ = ["potential_score"]

_POSITION_LOOKBACK = 60


def potential_score(df: pd.DataFrame, idx: int, regime: str) -> float:
    """计算某一天的潜力分（0~100）。"""
    if idx < 0 or idx >= len(df):
        raise IndexError(f"idx {idx} 超出数据范围")

    row = df.iloc[idx]
    close = _num(row.get("close"))
    if close is None or close <= 0:
        return 0.0

    score = 50.0
    ma_fast = _num(row.get("ma_fast"))
    ma_slow = _num(row.get("ma_slow"))
    slope = _num(row.get("ma_slow_slope"))
    weekly_ma = _num(row.get("weekly_ma"))
    breakout = _num(row.get("high_breakout"))
    ratio = _num(row.get("volume_ratio"))
    ret20 = _num(row.get("ret20"))

    # 趋势结构（28 分）
    if ma_fast is not None and close > ma_fast:
        score += 6.0
    if ma_fast is not None and ma_slow is not None and ma_fast > ma_slow:
        score += 8.0
    if slope is not None and slope > 0:
        score += 8.0
    if weekly_ma is not None and close > weekly_ma:
        score += 6.0

    # 距突破位（突破 +10，未突破按距离扣分，最多 -8）
    if breakout is not None and breakout > 0:
        gap = close / breakout - 1.0
        score += 10.0 if gap > 0 else max(-8.0, gap * 60.0)

    # 量能（0.5 倍 → -4；1.5 倍 → +4；2.5 倍以上 → +12）
    if ratio is not None:
        score += min(max((ratio - 1.0) * 8.0, -4.0), 12.0)

    # 20 日动量（±20% → ±8）
    if ret20 is not None:
        score += min(max(ret20 * 40.0, -8.0), 8.0)

    # 60 日位置（区间底部 -4，顶部 +4）
    window = df["close"].astype(float).iloc[max(0, idx - _POSITION_LOOKBACK + 1) : idx + 1]
    if len(window) >= 20:
        low, high = float(window.min()), float(window.max())
        if high > low:
            score += ((close - low) / (high - low) - 0.5) * 8.0

    # 大盘环境
    score += {"bullish": 4.0, "bearish": -8.0}.get(regime, 0.0)

    return round(min(max(score, 0.0), 100.0), 1)


def _num(value: object) -> float | None:
    try:
        result = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return None if pd.isna(result) else result
