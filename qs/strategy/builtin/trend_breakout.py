"""TrendBreakoutStrategy — 趋势突破 + 量价确认策略。

核心逻辑：
1. 周线定方向：周线均线多头排列（5周 > 10周 > 20周）→ 大趋势向上
2. 日线找买点：价格突破近 20 日最高价 + 成交量 > 20日均量 × 1.5 → 放量突破入场
3. 系统化出场：跌破 10 日最低价止损，ATR 管仓位大小

依赖约束（architecture §5）：
    strategy 可依赖 commons + market + portfolio（只读），不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass

from qs.market.market_regime import MarketRegime
from qs.market.types import MarketData
from qs.strategy.base import Strategy
from qs.strategy.indicators.atr import ATR
from qs.strategy.indicators.high_low_channel import HighLowChannel
from qs.strategy.indicators.sma import SMA
from qs.strategy.indicators.volume_ma import VolumeMA

__all__ = ["TrendBreakoutStrategy"]


@dataclass(frozen=True)
class _WeeklyBar:
    """一根周线的中间累积状态。"""

    open: float
    high: float
    low: float
    close: float
    volume: float


class TrendBreakoutStrategy(Strategy):
    """趋势突破 + 量价确认策略。

    使用方式::

        strat = TrendBreakoutStrategy()
        strat.on_start()
        for bar in data_feed:
            strat.on_bar(bar)
            for signal in strat.drain_signals():
                ...
    """

    def __init__(
        self,
        breakout_period: int = 20,
        stop_period: int = 10,
        atr_period: int = 14,
        volume_ma_period: int = 20,
        volume_ratio_threshold: float = 1.5,
        week_sma_short: int = 5,
        week_sma_mid: int = 10,
        week_sma_long: int = 20,
        risk_per_trade_pct: float = 0.02,
        trailing_stop_pct: float = 0.05,
    ) -> None:
        super().__init__()
        if breakout_period <= 0:
            raise ValueError(f"breakout_period 必须 > 0，当前 {breakout_period}")
        if stop_period <= 0:
            raise ValueError(f"stop_period 必须 > 0，当前 {stop_period}")
        if volume_ratio_threshold <= 0:
            raise ValueError(f"volume_ratio_threshold 必须 > 0，当前 {volume_ratio_threshold}")
        if not 0 < risk_per_trade_pct <= 1:
            raise ValueError(f"risk_per_trade_pct 必须 (0, 1]，当前 {risk_per_trade_pct}")
        if not 0 < trailing_stop_pct <= 1:
            raise ValueError(f"trailing_stop_pct 必须 (0, 1]，当前 {trailing_stop_pct}")

        self._breakout_period = breakout_period
        self._stop_period = stop_period
        self._atr_period = atr_period
        self._volume_ma_period = volume_ma_period
        self._volume_ratio_threshold = volume_ratio_threshold
        self._risk_per_trade_pct = risk_per_trade_pct
        self._trailing_stop_pct = trailing_stop_pct

        # 周线 SMA 参数
        self._week_sma_short_p = week_sma_short
        self._week_sma_mid_p = week_sma_mid
        self._week_sma_long_p = week_sma_long

        # 日线指标（on_start 中初始化）
        self._breakout_channel: HighLowChannel | None = None
        self._stop_channel: HighLowChannel | None = None
        self._atr: ATR | None = None
        self._volume_ma: VolumeMA | None = None

        # 周线指标（on_start 中初始化）
        self._week_sma_short: SMA | None = None
        self._week_sma_mid: SMA | None = None
        self._week_sma_long: SMA | None = None

        # 周线累积状态
        self._current_week: int | None = None
        self._weekly_accum: _WeeklyBar | None = None

        # 持仓状态
        self._in_position = False
        self._entry_price: float | None = None
        self._highest_since_entry: float | None = None

    def on_start(self) -> None:
        self._breakout_channel = HighLowChannel(self._breakout_period)
        self._stop_channel = HighLowChannel(self._stop_period)
        self._atr = ATR(self._atr_period)
        self._volume_ma = VolumeMA(self._volume_ma_period)

        self._week_sma_short = SMA(self._week_sma_short_p)
        self._week_sma_mid = SMA(self._week_sma_mid_p)
        self._week_sma_long = SMA(self._week_sma_long_p)

    def on_bar(self, bar: MarketData) -> None:
        """处理每根日线 K 线。"""
        assert self._breakout_channel is not None
        assert self._stop_channel is not None
        assert self._atr is not None
        assert self._volume_ma is not None

        # ── 1. 保存前一期的最高/最低价（用于判断突破和止损）──
        prev_breakout_highest = self._breakout_channel.highest if self._breakout_channel else None
        prev_stop_lowest = self._stop_channel.lowest if self._stop_channel else None

        # ── 2. 更新日线指标（包含当天 bar）──
        self._breakout_channel.update_bar(bar.high, bar.low)
        self._stop_channel.update_bar(bar.high, bar.low)
        self._atr.update_bar(bar.high, bar.low, bar.close)
        self._volume_ma.update(bar.volume)

        # ── 3. 累积周线 ──
        self._accumulate_weekly(bar)

        # ── 3.5 更新持仓期间最高价 ──
        if self._in_position and self._highest_since_entry is not None:
            self._highest_since_entry = max(self._highest_since_entry, bar.high)

        # ── 4. 交易逻辑（用前一期的高低价判断）──
        # 熊市不买入
        if self.regime == MarketRegime.BEARISH and not self._in_position:
            return

        if not self._in_position:
            self._check_buy(bar, prev_breakout_highest)
        else:
            self._check_sell(bar, prev_stop_lowest)

    # ── 周线聚合 ──

    def _accumulate_weekly(self, bar: MarketData) -> None:
        """从日线聚合周线 K 线，每完成一根周线更新周线 SMA。"""
        iso_week = bar.timestamp.isocalendar()[1]  # type: ignore[union-attr]
        iso_year = bar.timestamp.isocalendar()[0]  # type: ignore[union-attr]
        week_key = iso_year * 100 + iso_week

        if self._current_week is None:
            # 第一根 bar
            self._current_week = week_key
            self._weekly_accum = _WeeklyBar(
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                volume=bar.volume,
            )
            return

        if week_key == self._current_week:
            # 同一周，更新累积
            assert self._weekly_accum is not None
            self._weekly_accum = _WeeklyBar(
                open=self._weekly_accum.open,
                high=max(self._weekly_accum.high, bar.high),
                low=min(self._weekly_accum.low, bar.low),
                close=bar.close,
                volume=self._weekly_accum.volume + bar.volume,
            )
        else:
            # 新的一周开始 → 把上一根周线喂给 SMA
            self._feed_weekly_sma()
            # 开始累积新的一周
            self._current_week = week_key
            self._weekly_accum = _WeeklyBar(
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                volume=bar.volume,
            )

    def _feed_weekly_sma(self) -> None:
        """将累积好的周线喂给周线 SMA 指标。"""
        if self._weekly_accum is None:
            return
        close = self._weekly_accum.close
        assert self._week_sma_short is not None
        assert self._week_sma_mid is not None
        assert self._week_sma_long is not None
        self._week_sma_short.update(close)
        self._week_sma_mid.update(close)
        self._week_sma_long.update(close)

    def _is_weekly_bullish(self) -> bool:
        """判断周线是否多头排列：SMA5 > SMA10 > SMA20。"""
        assert self._week_sma_short is not None
        assert self._week_sma_mid is not None
        assert self._week_sma_long is not None
        if not (
            self._week_sma_short.is_ready
            and self._week_sma_mid.is_ready
            and self._week_sma_long.is_ready
        ):
            return False
        s5 = self._week_sma_short.value
        s10 = self._week_sma_mid.value
        s20 = self._week_sma_long.value
        if s5 is None or s10 is None or s20 is None:
            return False
        return s5 > s10 > s20

    # ── 买入逻辑 ──

    def _check_buy(self, bar: MarketData, prev_highest: float | None) -> None:
        """检查是否满足买入条件。"""
        assert self._atr is not None
        assert self._volume_ma is not None

        # 条件 1：周线多头排列
        if not self._is_weekly_bullish():
            return

        # 条件 2：日线指标就绪
        if not (self._atr.is_ready and self._volume_ma.is_ready):
            return

        if prev_highest is None:
            return

        # 条件 3：价格突破前一期的 N 日最高价
        if bar.close <= prev_highest:
            return

        # 条件 4：放量确认（当日成交量 > 均量 × 阈值）
        vol_ma = self._volume_ma.value
        if vol_ma is None or vol_ma <= 0:
            return
        if bar.volume < vol_ma * self._volume_ratio_threshold:
            return

        # 条件全部满足 → 计算仓位并买入
        atr_val = self._atr.value
        if atr_val is None or atr_val <= 0:
            return

        # 基于 ATR 的仓位管理：单笔风险 = 总权益 × risk_per_trade_pct
        # 仓位 = 单笔风险 / ATR
        if self._portfolio_view is None:
            return
        risk_amount = self._portfolio_view.total_equity * self._risk_per_trade_pct
        quantity = int(risk_amount / atr_val)
        # 向下取整到 100 的整数倍
        quantity = (quantity // 100) * 100
        if quantity <= 0:
            return

        self._in_position = True
        self._entry_price = bar.close
        self._highest_since_entry = bar.high
        self.buy(
            f"趋势突破: close={bar.close:.2f} > {self._breakout_period}日高点={prev_highest:.2f}, "
            f"放量={bar.volume / vol_ma:.1f}倍",
            quantity=quantity,
        )

    # ── 卖出逻辑 ──

    def _check_sell(self, bar: MarketData, prev_lowest: float | None) -> None:
        """检查是否触发止损（双轨：盈利用移动止损，亏损用固定止损）。"""
        # 盈利中：用移动止损
        if (
            self._entry_price is not None
            and bar.close > self._entry_price
            and self._highest_since_entry is not None
        ):
            trailing_line = self._highest_since_entry * (1 - self._trailing_stop_pct)
            if bar.close < trailing_line:
                highest = self._highest_since_entry
                self._in_position = False
                self._entry_price = None
                self._highest_since_entry = None
                self.sell(
                    f"移动止损: close={bar.close:.2f} < 最高{highest:.2f}×"
                    f"{1 - self._trailing_stop_pct:.0%}={trailing_line:.2f}",
                )
                return

        # 亏损或持平：用固定止损
        if prev_lowest is None:
            return
        if bar.close < prev_lowest:
            self._in_position = False
            self._entry_price = None
            self._highest_since_entry = None
            self.sell(
                f"跌破止损: close={bar.close:.2f} < {self._stop_period}日低点={prev_lowest:.2f}",
            )
