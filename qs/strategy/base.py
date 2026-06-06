"""T4.2.1: Strategy 抽象基类。

用户继承此类写自己的策略。框架在每根 K 线到达时调用 on_bar()，
用户在里面写决策逻辑，通过 buy()/sell() 产生 Signal。

依赖约束（architecture §5）：
    strategy 可依赖 commons + market + portfolio（只读），不依赖其他业务模块。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from qs.commons.signal import Signal
from qs.market.market_regime import MarketRegime, RegimeOverlay
from qs.market.types import MarketData
from qs.portfolio.view import PortfolioView

__all__ = ["Strategy"]

_HUNDRED = 100


class Strategy(ABC):
    """策略抽象基类。

    使用方式::

        class MyStrategy(Strategy):
            def on_start(self):
                self.sma = SMA(20)

            def on_bar(self, bar):
                self.sma.update(bar.close)
                if self.sma.is_ready:
                    self.buy("above SMA")

    子类必须实现 on_bar；on_start / on_finish 可选覆盖。
    """

    def __init__(self) -> None:
        self._signals: list[Signal] = []
        self._current_bar: MarketData | None = None
        self._portfolio_view: PortfolioView | None = None
        self._regime_overlay: RegimeOverlay | None = None

    @property
    def regime(self) -> MarketRegime:
        """当前市场状态（需要注入 RegimeOverlay 才生效）。"""
        if self._regime_overlay and self._current_bar:
            return self._regime_overlay.regime_at(str(self._current_bar.timestamp)[:10])
        return MarketRegime.RANGING

    @abstractmethod
    def on_bar(self, bar: MarketData) -> None:
        """每根新 K 线到达时被调用。子类必须实现。"""

    def on_start(self) -> None:  # noqa: B027
        """回测开始前调用一次，用于初始化指标。默认空实现。"""

    def on_finish(self) -> None:  # noqa: B027
        """回测结束后调用一次。默认空实现。"""

    def buy(self, reason: str, quantity: int | None = None) -> None:
        """产生买入信号。

        Args:
            reason: 买入原因（必填，写入交易日志）。
            quantity: 买入数量。None 时根据可用现金自动计算。
        """
        bar = self._require_bar()
        if quantity is None:
            quantity = self._calc_max_buy_quantity(bar.close)
        self._signals.append(
            Signal(
                timestamp=bar.timestamp,
                symbol=bar.symbol,
                direction="long",
                quantity=quantity,
                reason=reason,
            )
        )

    def sell(self, reason: str, quantity: int | None = None) -> None:
        """产生卖出信号。

        Args:
            reason: 卖出原因（必填）。
            quantity: 卖出数量。None 时卖出全部持仓。
        """
        bar = self._require_bar()
        if quantity is None:
            if self._portfolio_view is not None:
                quantity = self._portfolio_view.position_quantity
            else:
                quantity = 0
        self._signals.append(
            Signal(
                timestamp=bar.timestamp,
                symbol=bar.symbol,
                direction="long",
                quantity=-quantity,
                reason=reason,
            )
        )

    def drain_signals(self) -> list[Signal]:
        """返回当前累积的信号并清空队列。"""
        signals = self._signals
        self._signals = []
        return signals

    def _require_bar(self) -> MarketData:
        """确保当前 bar 已设置。"""
        if self._current_bar is None:
            raise RuntimeError("buy/sell 只能在 on_bar 内调用")
        return self._current_bar

    def _calc_max_buy_quantity(self, price: float) -> int:
        """根据可用现金计算最大可买数量（预扣手续费，向下取整到 100）。"""
        if self._portfolio_view is None or price <= 0:
            return 0
        # 预留 0.5% 给手续费 + 滑点
        available = self._portfolio_view.cash * 0.995
        max_qty = int(available / price)
        return (max_qty // _HUNDRED) * _HUNDRED
