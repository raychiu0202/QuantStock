"""服务端渲染的 SVG K 线图。

主图为 K 线 + MA20/MA60，副图为成交量柱 + 20 日均量线。
不依赖前端图表库，离线可用。

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

import pandas as pd

__all__ = ["render_kline_svg"]

_UP = "#dc2626"
_DOWN = "#16a34a"
_MA20 = "#2563eb"
_MA60 = "#f59e0b"
_VOL_MA = "#64748b"
_GRID = "#e2e8f0"
_TEXT = "#94a3b8"


def render_kline_svg(bars: pd.DataFrame, width: int = 920, height: int = 430) -> str:
    """把最近 N 根日线渲染为内联 SVG。"""
    if bars.empty:
        return '<div class="empty-state"><p>暂无行情数据</p></div>'

    n = len(bars)
    pad_left, pad_right = 8, 62
    pad_top, pad_bottom = 10, 22
    plot_w = max(width - pad_left - pad_right, 10)
    usable_h = max(height - pad_top - pad_bottom, 10)
    main_h = usable_h * 0.72
    vol_h = usable_h * 0.24
    price_top = pad_top
    price_bottom = price_top + main_h
    vol_top = price_bottom + usable_h * 0.04
    vol_bottom = vol_top + vol_h

    highs = bars["high"].astype(float)
    lows = bars["low"].astype(float)
    candidates = [float(highs.max()), float(lows.min())]
    for col in ("ma_fast", "ma_slow"):
        if col in bars:
            series = bars[col].astype(float).dropna()
            if not series.empty:
                candidates.extend([float(series.max()), float(series.min())])
    p_max, p_min = max(candidates), min(candidates)
    if p_max <= p_min:
        p_max, p_min = p_min + 1.0, p_min - 1.0

    volumes = bars["volume"].astype(float)
    v_max = float(volumes.max()) if len(volumes) and float(volumes.max()) > 0 else 1.0

    slot = plot_w / n
    body_w = max(1.2, slot * 0.62)
    xs = [pad_left + (i + 0.5) * slot for i in range(n)]

    def y_price(value: float) -> float:
        return price_top + (p_max - value) / (p_max - p_min) * main_h

    def y_vol(value: float) -> float:
        return vol_bottom - value / v_max * vol_h

    parts: list[str] = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" '
        f'style="display:block" xmlns="http://www.w3.org/2000/svg">'
    ]
    parts.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="#fff"/>')

    # 价格网格 + 右侧刻度
    for k in range(5):
        value = p_min + (p_max - p_min) * k / 4
        y = y_price(value)
        parts.append(
            f'<line x1="{pad_left}" y1="{y:.1f}" x2="{pad_left + plot_w}" y2="{y:.1f}" '
            f'stroke="{_GRID}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{pad_left + plot_w + 5}" y="{y + 3:.1f}" font-size="10" '
            f'fill="{_TEXT}">{value:.2f}</text>'
        )

    # 成交量区网格
    parts.append(
        f'<line x1="{pad_left}" y1="{vol_bottom}" x2="{pad_left + plot_w}" '
        f'y2="{vol_bottom}" stroke="{_GRID}" stroke-width="1"/>'
    )

    # K 线与成交量柱
    for i, (_, row) in enumerate(bars.iterrows()):
        open_p = float(row["open"])
        high_p = float(row["high"])
        low_p = float(row["low"])
        close_p = float(row["close"])
        color = _UP if close_p >= open_p else _DOWN
        x = xs[i]
        parts.append(
            f'<line x1="{x:.1f}" y1="{y_price(high_p):.1f}" x2="{x:.1f}" '
            f'y2="{y_price(low_p):.1f}" stroke="{color}" stroke-width="1"/>'
        )
        body_top = min(y_price(open_p), y_price(close_p))
        body_h = max(abs(y_price(open_p) - y_price(close_p)), 1.2)
        parts.append(
            f'<rect x="{x - body_w / 2:.1f}" y="{body_top:.1f}" '
            f'width="{body_w:.1f}" height="{body_h:.1f}" fill="{color}"/>'
        )
        vol = float(row["volume"])
        parts.append(
            f'<rect x="{x - body_w / 2:.1f}" y="{y_vol(vol):.1f}" '
            f'width="{body_w:.1f}" height="{max(vol_bottom - y_vol(vol), 0.5):.1f}" '
            f'fill="{color}" opacity="0.75"/>'
        )

    # 均线
    parts.append(_polyline(bars.get("ma_fast"), xs, y_price, _MA20, 1.3))
    parts.append(_polyline(bars.get("ma_slow"), xs, y_price, _MA60, 1.3))
    parts.append(_polyline(bars.get("vol_ma"), xs, y_vol, _VOL_MA, 1.0))

    # 最新收盘参考线
    last_close = float(bars["close"].iloc[-1])
    y_last = y_price(last_close)
    parts.append(
        f'<line x1="{pad_left}" y1="{y_last:.1f}" x2="{pad_left + plot_w}" '
        f'y2="{y_last:.1f}" stroke="{_TEXT}" stroke-width="1" stroke-dasharray="3 3"/>'
    )

    # 日期标签
    label_idx = sorted({0, n // 2, n - 1})
    for i in label_idx:
        date_text = _date_label(bars["date"].iloc[i])
        parts.append(
            f'<text x="{xs[i]:.1f}" y="{height - 6}" font-size="10" '
            f'fill="{_TEXT}" text-anchor="middle">{date_text}</text>'
        )

    # 图例
    parts.append(
        f'<text x="{pad_left + 4}" y="{pad_top + 12}" font-size="11" fill="{_MA20}">MA20</text>'
    )
    parts.append(
        f'<text x="{pad_left + 48}" y="{pad_top + 12}" font-size="11" fill="{_MA60}">MA60</text>'
    )
    parts.append(
        f'<text x="{pad_left + 92}" y="{pad_top + 12}" font-size="11" fill="{_TEXT}">'
        f"红涨绿跌</text>"
    )

    parts.append("</svg>")
    return "".join(parts)


def _polyline(
    series: pd.Series | None,
    xs: list[float],
    y_fn,
    color: str,
    stroke_width: float,
) -> str:
    """把均线序列转成 polyline，自动跳过空值。"""
    if series is None:
        return ""
    points: list[str] = []
    for x, value in zip(xs, series, strict=False):
        if pd.isna(value):
            continue
        points.append(f"{x:.1f},{y_fn(float(value)):.1f}")
    if len(points) < 2:
        return ""
    return (
        f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" '
        f'stroke-width="{stroke_width}" stroke-linejoin="round"/>'
    )


def _date_label(value: object) -> str:
    try:
        return pd.Timestamp(str(value)).strftime("%m-%d")
    except (TypeError, ValueError):
        return str(value)
