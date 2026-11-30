"""服务端渲染的 SVG K 线图。

主图为 K 线 + MA20/MA60，副图为成交量柱 + 20 日均量线。
鼠标悬停任意一根 K 线显示当日明细（开高低收、涨跌幅、成交量、均线、量比）。
不依赖前端图表库，离线可用。

依赖约束：web 可依赖所有模块。
"""

from __future__ import annotations

import pandas as pd

__all__ = ["aggregate_bars", "render_kline_svg"]

# 周期 → pandas resample 规则（周线按周五收盘）
_PERIOD_RULE = {"week": "W-FRI", "month": "ME"}

_UP = "#dc2626"
_DOWN = "#16a34a"
_MA20 = "#2563eb"
_MA60 = "#f59e0b"
_VOL_MA = "#64748b"
_GRID = "#e2e8f0"
_TEXT = "#94a3b8"

_CHART_SEQ = 0

_TOOLTIP_CSS = """<style>
.kline-wrap{position:relative}
.kline-hit{fill:transparent;pointer-events:all;cursor:crosshair}
.kline-hit:hover{fill:rgba(37,99,235,.08)}
.kline-tip{position:absolute;display:none;z-index:30;background:rgba(15,23,42,.93);
  color:#f8fafc;border-radius:8px;padding:8px 10px;font-size:12px;line-height:1.55;
  pointer-events:none;white-space:nowrap;box-shadow:0 6px 20px rgba(0,0,0,.28)}
.kline-tip .kt-date{color:#cbd5e1;margin-bottom:3px}
.kline-tip .kt-row{display:flex;justify-content:space-between;gap:14px}
.kline-tip .kt-row span{color:#94a3b8}
.kline-tip .up{color:#f87171}
.kline-tip .down{color:#4ade80}
</style>"""

_TOOLTIP_JS = """<script>
(function(){
  var wrap = document.getElementById('__ID__');
  if (!wrap) return;
  var tip = wrap.querySelector('.kline-tip');
  function row(k, v, cls) {
    return '<div class="kt-row' + (cls ? ' ' + cls : '') + '"><span>' + k + '</span><b>' + v + '</b></div>';
  }
  wrap.addEventListener('mousemove', function(ev) {
    var hit = ev.target.closest ? ev.target.closest('.kline-hit') : null;
    if (!hit) { tip.style.display = 'none'; return; }
    var d = hit.dataset;
    var pct = d.pct === '' ? null : parseFloat(d.pct);
    var cls = pct === null ? '' : (pct >= 0 ? 'up' : 'down');
    var pctText = pct === null ? '—' : (pct >= 0 ? '+' : '') + (pct * 100).toFixed(2) + '%';
    tip.innerHTML = '<div class="kt-date">' + d.date + '</div>' +
      row('开', d.open) + row('高', d.high) + row('低', d.low) +
      row('收', d.close, cls) + row('涨跌幅', pctText, cls) +
      row('成交量', d.vol) + row('量比', d.vr) +
      row('MA20', d.ma20) + row('MA60', d.ma60);
    tip.style.display = 'block';
    var rect = wrap.getBoundingClientRect();
    var x = ev.clientX - rect.left + 14;
    var y = ev.clientY - rect.top + 14;
    if (x + tip.offsetWidth > rect.width) x = ev.clientX - rect.left - tip.offsetWidth - 14;
    if (y + tip.offsetHeight > rect.height) y = ev.clientY - rect.top - tip.offsetHeight - 14;
    tip.style.left = Math.max(x, 0) + 'px';
    tip.style.top = Math.max(y, 0) + 'px';
  });
  wrap.addEventListener('mouseleave', function() { tip.style.display = 'none'; });
})();
</script>"""


def aggregate_bars(bars: pd.DataFrame, period: str) -> pd.DataFrame:
    """把日线聚合为周线/月线；period 非 week/month 时原样返回。"""
    rule = _PERIOD_RULE.get(period)
    if rule is None or bars.empty:
        return bars

    frame = bars.copy()
    frame["date"] = pd.to_datetime(frame["date"])
    agg = (
        frame.set_index("date")
        .resample(rule)
        .agg(
            {
                "open": "first",
                "high": "max",
                "low": "min",
                "close": "last",
                "volume": "sum",
            }
        )
        .dropna(subset=["open", "high", "low", "close"])
        .reset_index()
    )
    agg["ma_fast"] = agg["close"].rolling(20).mean()
    agg["ma_slow"] = agg["close"].rolling(60).mean()
    agg["vol_ma"] = agg["volume"].rolling(20).mean()
    return agg


def render_kline_svg(bars: pd.DataFrame, width: int = 920, height: int = 430) -> str:
    """把最近 N 根日线渲染为内联 SVG（含悬停明细）。"""
    if bars.empty:
        return '<div class="empty-state"><p>暂无行情数据</p></div>'

    global _CHART_SEQ
    _CHART_SEQ += 1
    chart_id = f"kline-{_CHART_SEQ}"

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
    vol_ma = (
        bars["vol_ma"].astype(float)
        if "vol_ma" in bars
        else volumes.rolling(20, min_periods=1).mean()
    )
    prev_closes = bars["close"].astype(float).shift(1)

    slot = plot_w / n
    body_w = max(1.2, slot * 0.62)
    xs = [pad_left + (i + 0.5) * slot for i in range(n)]

    def y_price(value: float) -> float:
        return price_top + (p_max - value) / (p_max - p_min) * main_h

    def y_vol(value: float) -> float:
        return vol_bottom - value / v_max * vol_h

    parts: list[str] = [
        f'<div class="kline-wrap" id="{chart_id}">',
        _TOOLTIP_CSS,
        f'<svg viewBox="0 0 {width} {height}" width="100%" '
        f'style="display:block" xmlns="http://www.w3.org/2000/svg">',
    ]
    parts.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="#fff"/>')

    # 价格网格 + 右侧刻度（低价标的用 3 位小数）
    price_spec = ".3f" if p_max < 10 else ".2f"
    for k in range(5):
        value = p_min + (p_max - p_min) * k / 4
        y = y_price(value)
        parts.append(
            f'<line x1="{pad_left}" y1="{y:.1f}" x2="{pad_left + plot_w}" y2="{y:.1f}" '
            f'stroke="{_GRID}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{pad_left + plot_w + 5}" y="{y + 3:.1f}" font-size="10" '
            f'fill="{_TEXT}">{value:{price_spec}}</text>'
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
        f"红涨绿跌 · 悬停查看明细</text>"
    )

    # 透明命中区（悬停明细）
    for i, (_, row) in enumerate(bars.iterrows()):
        open_p = float(row["open"])
        close_p = float(row["close"])
        vol = float(row["volume"])
        prev = prev_closes.iloc[i]
        pct = close_p / float(prev) - 1.0 if pd.notna(prev) and float(prev) > 0 else None
        ma20 = row.get("ma_fast")
        ma60 = row.get("ma_slow")
        vma = vol_ma.iloc[i]
        parts.append(
            f'<rect class="kline-hit" x="{xs[i] - slot / 2:.1f}" y="0" '
            f'width="{slot:.2f}" height="{height}" '
            f'data-date="{_full_date(row["date"])}" '
            f'data-open="{open_p:.3f}" data-high="{float(row["high"]):.3f}" '
            f'data-low="{float(row["low"]):.3f}" data-close="{close_p:.3f}" '
            f'data-pct="{"" if pct is None else f"{pct:.5f}"}" '
            f'data-vol="{_fmt_volume(vol)}" '
            f'data-vr="{_fmt_ratio(vol, vma)}" '
            f'data-ma20="{_fmt_price(ma20)}" data-ma60="{_fmt_price(ma60)}"/>'
        )

    parts.append("</svg>")
    parts.append('<div class="kline-tip"></div>')
    parts.append(_TOOLTIP_JS.replace("__ID__", chart_id))
    parts.append("</div>")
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


def _full_date(value: object) -> str:
    try:
        return pd.Timestamp(str(value)).strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return str(value)


def _fmt_price(value: object) -> str:
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return "—"
    if pd.isna(number):
        return "—"
    return f"{number:.3f}"


def _fmt_ratio(vol: float, vol_ma: object) -> str:
    try:
        average = float(vol_ma)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return "—"
    if pd.isna(average) or average <= 0:
        return "—"
    return f"{vol / average:.2f}"


def _fmt_volume(value: float) -> str:
    if value >= 1e8:
        return f"{value / 1e8:.2f}亿"
    if value >= 1e4:
        return f"{value / 1e4:.1f}万"
    return f"{value:.0f}"
