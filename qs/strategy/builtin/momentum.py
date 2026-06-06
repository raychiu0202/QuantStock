"""MomentumStrategy — 价格动量策略。

核心逻辑：
1. 趋势过滤：价格在 SMA 之上 → 大趋势向上
2. 动量确认：ROC > 阈值 → 短期上涨动能强
3. 仓位管理：ATR 控制单笔风险
4. 双轨止损：盈利用移动止损，亏损用固定止损

依赖约束（architecture §5）：
    strategy 可依赖 commons + market + portfolio（只读），不依赖其他业务模块。
"""

from __future__ import annotations

from qs.market.market_regime import MarketRegime
from qs.market.types import MarketData
from qs.strategy.base import Strategy
from qs.strategy.indicators.atr import ATR
from qs.strategy.indicators.roc import ROC
from qs.strategy.indicators.sma import SMA

__all__ = ["MomentumStrategy"]


class MomentumStrategy(Strategy):
    """价格动量策略。

    使用方式::

        strat = MomentumStrategy()
        strat.on_start()
        for bar in data_feed:
            strat.on_bar(bar)
            for signal in strat.drain_signals():
                ...
    """

    def __init__(
        self,
        roc_period: int = 12,
        sma_period: int = 30,
        atr_period: int = 14,
        roc_threshold: float = 5.0,
        risk_per_trade_pct: float = 0.02,
        trailing_stop_pct: float = 0.05,
    ) -> None:
        super().__init__()
        if roc_period <= 0:
            raise ValueError(f"roc_period 必须 > 0，当前 {roc_period}")
        if sma_period <= 0:
            raise ValueError(f"sma_period 必须 > 0，当前 {sma_period}")
        if roc_threshold <= 0:
            raise ValueError(f"roc_threshold 必须 > 0，当前 {roc_threshold}")
        if not 0 < risk_per_trade_pct <= 1:
            raise ValueError(f"risk_per_trade_pct 必须 (0, 1]，当前 {risk_per_trade_pct}")
        if not 0 < trailing_stop_pct <= 1:
            raise ValueError(f"trailing_stop_pct 必须 (0, 1]，当前 {trailing_stop_pct}")

        self._roc_period = roc_period
        self._sma_period = sma_period
        self._atr_period = atr_period
        self._roc_threshold = roc_threshold
        self._risk_per_trade_pct = risk_per_trade_pct
        self._trailing_stop_pct = trailing_stop_pct

        # 指标（on_start 中初始化）
        self._roc: ROC | None = None
        self._sma: SMA | None = None
        self._atr: ATR | None = None

        # 持仓状态
        self._in_position = False
        self._entry_price: float | None = None
        self._highest_since_entry: float | None = None

    def on_start(self) -> None:
        self._roc = ROC(self._roc_period)
        self._sma = SMA(self._sma_period)
        self._atr = ATR(self._atr_period)

    def on_bar(self, bar: MarketData) -> None:
        assert self._roc is not None
        assert self._sma is not None
        assert self._atr is not None

        # 更新指标
        self._roc.update(bar.close)
        self._sma.update(bar.close)
        self._atr.update_bar(bar.high, bar.low, bar.close)

        # 更新持仓期间最高价
        if self._in_position and self._highest_since_entry is not None:
            self._highest_since_entry = max(self._highest_since_entry, bar.high)

        # 交易逻辑
        # 熊市不追高
        if self.regime == MarketRegime.BEARISH and not self._in_position:
            return

        if not self._in_position:
            self._check_buy(bar)
        else:
            self._check_sell(bar)

    def _check_buy(self, bar: MarketData) -> None:
        assert self._roc is not None
        assert self._sma is not None
        assert self._atr is not None

        # 指标就绪检查
        if not (self._roc.is_ready and self._sma.is_ready and self._atr.is_ready):
            return

        roc_val = self._roc.value
        sma_val = self._sma.value
        atr_val = self._atr.value

        if roc_val is None or sma_val is None or atr_val is None:
            return

        # 条件 1：趋势过滤 — 价格在 SMA 之上
        if bar.close <= sma_val:
            return

        # 条件 2：动量确认 — ROC > 阈值
        if roc_val < self._roc_threshold:
            return

        # ATR 仓位管理
        if self._portfolio_view is None:
            return
        risk_amount = self._portfolio_view.total_equity * self._risk_per_trade_pct
        if atr_val <= 0:
            return
        quantity = int(risk_amount / atr_val)
        quantity = (quantity // 100) * 100
        if quantity <= 0:
            return

        self._in_position = True
        self._entry_price = bar.close
        self._highest_since_entry = bar.high
        self.buy(
            f"动量买入: ROC={roc_val:.1f}%>{self._roc_threshold}%, "
            f"close={bar.close:.2f}>SMA{sma_val:.2f}",
            quantity=quantity,
        )

    def _check_sell(self, bar: MarketData) -> None:
        assert self._roc is not None
        assert self._sma is not None

        # 出场条件 1：移动止损（盈利中）
        if (
            self._entry_price is not None
            and bar.close > self._entry_price
            and self._highest_since_entry is not None
        ):
            trailing_line = self._highest_since_entry * (1 - self._trailing_stop_pct)
            if bar.close < trailing_line:
                highest = self._highest_since_entry
                self._exit_position()
                self.sell(
                    f"移动止损: close={bar.close:.2f} < 最高{highest:.2f}x"
                    f"{1 - self._trailing_stop_pct:.0%}={trailing_line:.2f}",
                )
                return

        # 出场条件 2：ROC 转负 — 动量消失
        if self._roc.is_ready:
            roc_val = self._roc.value
            if roc_val is not None and roc_val < 0:
                self._exit_position()
                self.sell(f"动量消失: ROC={roc_val:.1f}%<0")
                return

        # 出场条件 3：跌破 SMA — 趋势破坏
        if self._sma.is_ready:
            sma_val = self._sma.value
            if sma_val is not None and bar.close < sma_val:
                self._exit_position()
                self.sell(
                    f"趋势破坏: close={bar.close:.2f}<SMA{sma_val:.2f}",
                )

    def _exit_position(self) -> None:
        """重置持仓状态。"""
        self._in_position = False
        self._entry_price = None
        self._highest_since_entry = None
