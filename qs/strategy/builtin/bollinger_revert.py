"""BollingerRevertStrategy — 布林带均值回归策略。

核心逻辑：
1. 价格跌破下轨 + RSI 超卖（< 30）→ 超跌反弹入场
2. 价格回归中轨 → 获利出场
3. ATR 管仓位 + 移动止损保护

适用于震荡市/箱体整理行情，与 TrendBreakoutStrategy 形成互补。

依赖约束（architecture §5）：
    strategy 可依赖 commons + market + portfolio（只读），不依赖其他业务模块。
"""

from __future__ import annotations

from qs.market.market_regime import MarketRegime
from qs.market.types import MarketData
from qs.strategy.base import Strategy
from qs.strategy.indicators.atr import ATR
from qs.strategy.indicators.bollinger_bands import BollingerBands
from qs.strategy.indicators.rsi import RSI

__all__ = ["BollingerRevertStrategy"]


class BollingerRevertStrategy(Strategy):
    """布林带均值回归策略。

    使用方式::

        strat = BollingerRevertStrategy()
        strat.on_start()
        for bar in data_feed:
            strat.on_bar(bar)
            for signal in strat.drain_signals():
                ...
    """

    def __init__(
        self,
        bb_period: int = 20,
        bb_num_std: float = 2.0,
        rsi_period: int = 14,
        rsi_oversold: float = 30.0,
        atr_period: int = 14,
        risk_per_trade_pct: float = 0.02,
        trailing_stop_pct: float = 0.05,
    ) -> None:
        super().__init__()
        if bb_period <= 0:
            raise ValueError(f"bb_period 必须 > 0，当前 {bb_period}")
        if rsi_oversold <= 0 or rsi_oversold >= 50:
            raise ValueError(f"rsi_oversold 应在 (0, 50)，当前 {rsi_oversold}")
        if not 0 < risk_per_trade_pct <= 1:
            raise ValueError(f"risk_per_trade_pct 必须 (0, 1]，当前 {risk_per_trade_pct}")
        if not 0 < trailing_stop_pct <= 1:
            raise ValueError(f"trailing_stop_pct 必须 (0, 1]，当前 {trailing_stop_pct}")

        self._bb_period = bb_period
        self._bb_num_std = bb_num_std
        self._rsi_period = rsi_period
        self._rsi_oversold = rsi_oversold
        self._atr_period = atr_period
        self._risk_per_trade_pct = risk_per_trade_pct
        self._trailing_stop_pct = trailing_stop_pct

        # 指标（on_start 中初始化）
        self._bb: BollingerBands | None = None
        self._rsi: RSI | None = None
        self._atr: ATR | None = None

        # 持仓状态
        self._in_position = False
        self._entry_price: float | None = None
        self._highest_since_entry: float | None = None

    def on_start(self) -> None:
        self._bb = BollingerBands(self._bb_period, self._bb_num_std)
        self._rsi = RSI(self._rsi_period)
        self._atr = ATR(self._atr_period)

    def on_bar(self, bar: MarketData) -> None:
        """处理每根 K 线。"""
        assert self._bb is not None
        assert self._rsi is not None
        assert self._atr is not None

        # 保存前一期的下轨/中轨（用于判断突破）
        prev_lower = self._bb.lower
        prev_middle = self._bb.middle

        # 更新指标
        self._bb.update(bar.close)
        self._rsi.update(bar.close)
        self._atr.update_bar(bar.high, bar.low, bar.close)

        # 更新持仓期间最高价
        if self._in_position and self._highest_since_entry is not None:
            self._highest_since_entry = max(self._highest_since_entry, bar.high)

        # 交易逻辑
        # 熊市不做均值回归（"底下还有地下室"）
        if self.regime == MarketRegime.BEARISH and not self._in_position:
            return

        if not self._in_position:
            self._check_buy(bar, prev_lower)
        else:
            self._check_sell(bar, prev_middle)

    def _check_buy(self, bar: MarketData, prev_lower: float | None) -> None:
        """检查买入条件：价格跌破下轨 + RSI 超卖。"""
        assert self._rsi is not None
        assert self._atr is not None

        # 条件 1：指标就绪
        if not (self._bb is not None and self._rsi.is_ready and self._atr.is_ready):
            return

        # 条件 2：RSI 超卖
        rsi_val = self._rsi.value
        if rsi_val is None or rsi_val >= self._rsi_oversold:
            return

        # 条件 3：收盘价低于前一期的下轨
        if prev_lower is None or bar.close >= prev_lower:
            return

        # ATR 仓位管理
        atr_val = self._atr.value
        if atr_val is None or atr_val <= 0:
            return

        if self._portfolio_view is None:
            return

        risk_amount = self._portfolio_view.total_equity * self._risk_per_trade_pct
        quantity = int(risk_amount / atr_val)
        quantity = (quantity // 100) * 100
        if quantity <= 0:
            return

        self._in_position = True
        self._entry_price = bar.close
        self._highest_since_entry = bar.high
        self.buy(
            f"超跌反弹: close={bar.close:.2f} < 下轨={prev_lower:.2f}, RSI={rsi_val:.1f}",
            quantity=quantity,
        )

    def _check_sell(self, bar: MarketData, prev_middle: float | None) -> None:
        """检查卖出条件：回归中轨获利 / 移动止损 / 固定止损。"""
        # 条件 1：盈利中 → 移动止损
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

        # 条件 2：价格回归中轨 → 获利出场
        if prev_middle is not None and bar.close >= prev_middle:
            self._in_position = False
            self._entry_price = None
            self._highest_since_entry = None
            self.sell(
                f"回归中轨: close={bar.close:.2f} >= 中轨={prev_middle:.2f}",
            )
            return

        # 条件 3：亏损止损（收盘跌破买入价 × (1 - 3×trailing_pct)）
        if self._entry_price is not None:
            stop_line = self._entry_price * (1 - self._trailing_stop_pct * 3)
            if bar.close < stop_line:
                entry = self._entry_price
                self._in_position = False
                self._entry_price = None
                self._highest_since_entry = None
                self.sell(
                    f"固定止损: close={bar.close:.2f} < "
                    f"买入价{entry:.2f}×{1 - self._trailing_stop_pct * 3:.0%}",
                )
