"""标的详情分析 — 解释「为什么给出这个建议」。

把每日信号背后的依据展开成普通人能看懂的内容：
    1. 常用因子：收盘、均线、ATR、量比、RSI、60 日位置、成交额等
    2. 量价分析：放量/缩量、上涨日与下跌日量能对比、OBV 方向
    3. 规则检查：空仓看建仓条件，持仓看止损/减仓/清仓/加仓条件

规则与每日信号、回测共用 TrendAnalyzer，避免三套口径。

依赖约束（architecture §5）：
    signal 可依赖 commons + market + strategy + risk + storage + factor + ml。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from qs.market.market_regime import detect_regime
from qs.market.names import get_name
from qs.signal.portfolio import PortfolioManager
from qs.signal.service import SignalService
from qs.signal.types import Holding
from qs.strategy.builtin.trend_follow import TrendAnalyzer, TrendDecision, TrendPosition

__all__ = [
    "Condition",
    "FrameAnalysis",
    "SymbolDetail",
    "analyze_frame",
    "build_symbol_detail",
]

_REGIME_CN = {"bullish": "牛市", "bearish": "熊市", "ranging": "震荡"}
_RSI_PERIOD = 14
_POSITION_LOOKBACK = 60


@dataclass(frozen=True)
class Condition:
    """一条规则检查项。"""

    label: str
    passed: bool
    current: str
    required: str


@dataclass
class FrameAnalysis:
    """单只标的的可解释分析结果。"""

    decision: TrendDecision
    factors: list[tuple[str, str]]
    conditions: list[Condition]
    volume_analysis: list[str]


@dataclass
class SymbolDetail:
    """详情页所需的全部数据。"""

    symbol: str
    name: str
    data_date: str
    regime: str
    holding: Holding | None
    action: str
    quantity: int
    price: float
    stop_price: float
    reason: str
    bars: pd.DataFrame
    factors: list[tuple[str, str]]
    conditions: list[Condition]
    volume_analysis: list[str]


def build_symbol_detail(
    symbol: str,
    config_path: Path | None = None,
    portfolio_dir: Path | None = None,
    data_dir: Path | None = None,
) -> SymbolDetail:
    """加载数据并生成单只标的详情；数据缺失时抛 FileNotFoundError。"""
    svc = SignalService(
        config_path=config_path,
        portfolio_dir=portfolio_dir,
        data_dir=data_dir,
    )
    frames = svc.load_frames()
    if symbol not in frames:
        raise KeyError(f"标的 {symbol} 不在交易池中")

    df = frames[symbol]
    index_df = frames[svc.config.index_symbol]
    regime = detect_regime(index_df["close"]).regime.value

    holdings = {h.symbol: h for h in PortfolioManager(portfolio_dir).load()}
    holding = holdings.get(symbol)
    position = svc.build_position(holding, df) if holding else None

    idx = len(df) - 1
    analysis = analyze_frame(df, idx, position, regime, svc.analyzer)
    decision = analysis.decision
    close = float(df["close"].iloc[idx])
    action, quantity = svc.resolve_action(
        decision.action, position, svc.config.capital, close, decision.stop_distance
    )

    return SymbolDetail(
        symbol=symbol,
        name=get_name(symbol),
        data_date=str(df["date"].iloc[idx].date()),
        regime=regime,
        holding=holding,
        action=action,
        quantity=quantity,
        price=round(close, 3),
        stop_price=round(decision.stop_price, 3),
        reason=decision.reason,
        bars=df.copy(),
        factors=analysis.factors,
        conditions=analysis.conditions,
        volume_analysis=analysis.volume_analysis,
    )


def analyze_frame(
    df: pd.DataFrame,
    idx: int,
    position: TrendPosition | None,
    regime: str,
    analyzer: TrendAnalyzer | None = None,
) -> FrameAnalysis:
    """基于已 prepare() 的 DataFrame 生成因子、规则与量价解读。"""
    if idx < 0 or idx >= len(df):
        raise IndexError(f"idx {idx} 超出数据范围")

    row = df.iloc[idx]
    decision = _evaluate(analyzer or TrendAnalyzer(), df, idx, position, regime)
    factors = _build_factors(df, idx, row)
    conditions = (
        _holding_conditions(row, position, regime)
        if position is not None
        else _entry_conditions(row, regime)
    )
    volume_analysis = _volume_analysis(df, idx, row)
    return FrameAnalysis(
        decision=decision,
        factors=factors,
        conditions=conditions,
        volume_analysis=volume_analysis,
    )


# ── 因子 ──


def _build_factors(df: pd.DataFrame, idx: int, row: pd.Series) -> list[tuple[str, str]]:
    close = float(row["close"])
    close_series = df["close"].astype(float).iloc[: idx + 1]
    atr = _num(row.get("atr"))
    turnover = df["close"].astype(float) * df["volume"].astype(float)
    amount = float(turnover.iloc[max(0, idx - 19) : idx + 1].mean())
    window = close_series.tail(_POSITION_LOOKBACK)
    low, high = float(window.min()), float(window.max())
    position_pct = (close - low) / (high - low) if high > low else 0.5

    return [
        ("收盘价", _price(close)),
        ("MA20", _price(row.get("ma_fast"))),
        ("MA60", _price(row.get("ma_slow"))),
        ("MA60 斜率（20日）", _fmt(row.get("ma_slow_slope"), signed=True, digits=3)),
        ("20 日涨幅", _pct(row.get("ret20"))),
        ("ATR14", _price(atr)),
        ("ATR 占价", _ratio_pct(atr, close)),
        ("量比", _fmt(row.get("volume_ratio"))),
        ("距 20 日高点", _distance(close, _num(row.get("high_breakout")))),
        ("周线 MA20", _price(row.get("weekly_ma"))),
        ("RSI14", f"{_rsi(close_series):.1f}"),
        ("60 日位置", f"{position_pct:.0%}"),
        ("20 日平均成交额", _amount(amount)),
    ]


# ── 规则检查 ──


def _entry_conditions(row: pd.Series, regime: str) -> list[Condition]:
    close = float(row["close"])
    ma_fast, ma_slow = _num(row.get("ma_fast")), _num(row.get("ma_slow"))
    weekly_ma = _num(row.get("weekly_ma"))
    slope = _num(row.get("ma_slow_slope"))
    breakout = _num(row.get("high_breakout"))
    ratio = _num(row.get("volume_ratio"))
    return [
        Condition(
            "大盘不是熊市",
            regime != "bearish",
            _REGIME_CN.get(regime, regime),
            "牛市或震荡",
        ),
        Condition(
            "周线收盘 > 20 周均线",
            weekly_ma is not None and close > weekly_ma,
            f"收盘 {_price(close)} / 周线MA {_price(weekly_ma)}",
            "收盘站上 20 周均线",
        ),
        Condition(
            "收盘 > MA20",
            ma_fast is not None and close > ma_fast,
            f"收盘 {_price(close)} / MA20 {_price(ma_fast)}",
            "收盘在 MA20 上方",
        ),
        Condition(
            "MA20 > MA60",
            ma_fast is not None and ma_slow is not None and ma_fast > ma_slow,
            f"MA20 {_price(ma_fast)} / MA60 {_price(ma_slow)}",
            "短均线在长均线上方",
        ),
        Condition(
            "MA60 向上（20 日斜率 > 0）",
            slope is not None and slope > 0,
            _fmt(slope, signed=True, digits=3),
            "大于 0",
        ),
        Condition(
            "收盘突破前 20 日高点",
            breakout is not None and close > breakout,
            f"收盘 {_price(close)} / 前高 {_price(breakout)}",
            "收盘高于前 20 日最高价",
        ),
        Condition(
            "量比 ≥ 1.5（放量确认）",
            ratio is not None and ratio >= 1.5,
            _fmt(ratio),
            "≥ 1.5",
        ),
    ]


def _holding_conditions(row: pd.Series, position: TrendPosition, regime: str) -> list[Condition]:
    close = float(row["close"])
    ma_fast, ma_slow = _num(row.get("ma_fast")), _num(row.get("ma_slow"))
    breakout = _num(row.get("high_breakout"))
    ratio = _num(row.get("volume_ratio"))
    one_r = position.entry_price + position.initial_stop_distance
    add_ready = (
        not position.added
        and close >= one_r
        and breakout is not None
        and close > breakout
        and ratio is not None
        and ratio >= 1.5
    )
    return [
        Condition(
            "未触发止损（收盘 ≥ 止损线）",
            close >= position.stop_price,
            f"收盘 {_price(close)} / 止损 {_price(position.stop_price)}",
            "收盘价不低于止损线",
        ),
        Condition(
            "未跌破 MA60",
            ma_slow is not None and close >= ma_slow,
            f"收盘 {_price(close)} / MA60 {_price(ma_slow)}",
            "收盘价不低于 MA60",
        ),
        Condition(
            "非「大盘转熊 + 跌破 MA20」",
            not (regime == "bearish" and ma_fast is not None and close < ma_fast),
            f"大盘 {_REGIME_CN.get(regime, regime)} / MA20 {_price(ma_fast)}",
            "两者不能同时成立",
        ),
        Condition(
            "未连续 2 日跌破 MA20（不触发减仓）",
            position.below_ma20_count < 2,
            f"连续跌破 {position.below_ma20_count} 日",
            "少于 2 日",
        ),
        Condition(
            "加仓条件（浮盈 ≥ 1R + 放量突破）",
            position.added or add_ready,
            "已加仓" if position.added else ("满足，可加仓" if add_ready else "尚未满足"),
            "浮盈 1R 且再次放量突破",
        ),
    ]


# ── 量价解读 ──


def _volume_analysis(df: pd.DataFrame, idx: int, row: pd.Series) -> list[str]:
    volume = df["volume"].astype(float).iloc[: idx + 1]
    close = df["close"].astype(float).iloc[: idx + 1]
    ratio = _num(row.get("volume_ratio"))
    sentences: list[str] = []

    if ratio is not None:
        tone = "放量" if ratio >= 1.5 else ("缩量" if ratio < 1.0 else "正常")
        sentences.append(f"量比 {ratio:.2f}：今天成交是近 20 日均量的 {ratio:.2f} 倍，属于{tone}。")

    if len(volume) >= 20:
        vol5 = float(volume.tail(5).mean())
        vol20 = float(volume.tail(20).mean())
        if vol20 > 0:
            v_ratio = vol5 / vol20
            trend = "在放大" if v_ratio > 1.1 else ("在萎缩" if v_ratio < 0.9 else "基本平稳")
            sentences.append(f"近 5 日均量是近 20 日均量的 {v_ratio:.2f} 倍，短期量能{trend}。")

        recent = pd.DataFrame({"close": close.iloc[-20:], "volume": volume.iloc[-20:]})
        diff = recent["close"].diff()
        up_vol = float(recent.loc[diff > 0, "volume"].mean())
        down_vol = float(recent.loc[diff < 0, "volume"].mean())
        if up_vol > 0 and down_vol > 0:
            u_ratio = up_vol / down_vol
            verdict = (
                "上涨放量、下跌缩量，量价配合健康。"
                if u_ratio > 1.1
                else ("下跌日量能更大，抛压偏重。" if u_ratio < 0.9 else "上涨与下跌量能接近。")
            )
            sentences.append(f"近 20 日上涨日均量是下跌日的 {u_ratio:.2f} 倍，{verdict}")

        change = close.diff()
        sign = change.gt(0).astype(int) - change.lt(0).astype(int)
        obv = (sign * volume).cumsum()
        if len(obv) >= 21:
            delta = float(obv.iloc[-1] - obv.iloc[-21])
            trend_text = "上升，资金整体流入" if delta > 0 else "下降，资金整体流出"
            sentences.append(f"OBV（能量潮）近 20 日{trend_text}。")

    close_now = float(row["close"])
    breakout = _num(row.get("high_breakout"))
    if breakout is not None and breakout > 0:
        gap = close_now / breakout - 1.0
        gap_text = f"高 {gap:.1%}" if gap >= 0 else f"差 {abs(gap):.1%}"
        prefix = f"收盘 {_price(close_now)} 对比前 20 日高点 {_price(breakout)}，{gap_text}"
        if close_now > breakout:
            if ratio is not None and ratio >= 1.5:
                sentences.append(f"{prefix}，且伴随放量，属于放量突破。")
            else:
                sentences.append(f"{prefix}，但量能一般，突破力度待确认。")
        elif ratio is not None and ratio < 1.0:
            sentences.append(f"{prefix}，且成交缩量，属于缩量回调。")
        else:
            sentences.append(f"{prefix}，尚未突破。")

    if not sentences:
        sentences.append("数据不足，暂时无法给量价解读。")
    return sentences


# ── 工具 ──


def _evaluate(
    analyzer: TrendAnalyzer,
    df: pd.DataFrame,
    idx: int,
    position: TrendPosition | None,
    regime: str,
) -> TrendDecision:
    row = df.iloc[idx]
    required = ("ma_fast", "ma_slow", "ma_slow_slope", "high_breakout", "atr")
    if any(pd.isna(row[c]) for c in required):
        return TrendDecision(
            action="none",
            reason="数据不足，暂时无法判断（需要更多历史数据才能形成信号）",
            stop_price=0.0,
            stop_distance=0.0,
            score=0.0,
            volume_ratio=0.0,
        )

    decision = analyzer.evaluate(df, idx, position, regime)
    if decision.action == "none" and not decision.reason:
        reason = (
            "大盘熊市，只管理持仓、不建新仓"
            if regime == "bearish"
            else "未满足右侧突破条件（趋势/突破/量能），继续等待"
        )
        return TrendDecision(
            action="none",
            reason=reason,
            stop_price=0.0,
            stop_distance=0.0,
            score=0.0,
            volume_ratio=0.0,
        )
    return decision


def _num(value: object) -> float | None:
    """把可能是 NaN 的值转为 float；无效返回 None。"""
    try:
        result = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return None if np.isnan(result) else result


def _fmt(value: object, signed: bool = False, digits: int = 2) -> str:
    number = _num(value)
    if number is None:
        return "-"
    return f"{number:+.{digits}f}" if signed else f"{number:.{digits}f}"


def _price(value: object) -> str:
    """价格显示：10 元以下保留 3 位小数，避免低价 ETF 被四舍五入失真。"""
    number = _num(value)
    if number is None:
        return "-"
    return f"{number:.3f}" if abs(number) < 10 else f"{number:.2f}"


def _pct(value: object) -> str:
    number = _num(value)
    return "-" if number is None else f"{number:+.1%}"


def _ratio_pct(part: float | None, whole: float) -> str:
    if part is None or whole <= 0:
        return "-"
    return f"{part / whole:.1%}"


def _distance(price: float, reference: float | None) -> str:
    if reference is None or reference <= 0:
        return "-"
    return f"{(price - reference) / reference:+.1%}"


def _amount(value: float) -> str:
    if value >= 1e8:
        return f"{value / 1e8:.2f} 亿"
    if value >= 1e4:
        return f"{value / 1e4:.1f} 万"
    return f"{value:.0f}"


def _rsi(close: pd.Series, period: int = _RSI_PERIOD) -> float:
    delta = close.diff()
    gain = delta.clip(lower=0.0).rolling(period).mean().iloc[-1]
    loss = (-delta.clip(upper=0.0)).rolling(period).mean().iloc[-1]
    if pd.isna(gain) or pd.isna(loss):
        return 50.0
    if loss == 0:
        return 100.0 if gain > 0 else 50.0
    return float(100.0 - 100.0 / (1.0 + gain / loss))
