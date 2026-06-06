"""T7.3.2: StopLossManager — 止损止盈管理器。

散户亏钱主因是不止损。本模块提供三种模式：
1. 固定止损（stop_loss_pct）：亏损超过 X% 就止损
2. 固定止盈（take_profit_pct）：盈利超过 X% 就止盈（use_trailing=False 时生效）
3. 移动止盈（trailing_stop_pct）：从最高点回撤超过 X% 就止盈

使用方式（在策略中使用）::

    manager = StopLossManager(StopLossConfig(stop_loss_pct=0.05))

    # 买入后记录
    manager.on_buy(symbol, price=10.0, quantity=100)

    # 每 bar 检查
    trigger = manager.check(symbol, high=bar.high, low=bar.low)
    if trigger:
        self.sell(trigger)  # 止损/止盈卖出

    # 卖出后清理
    manager.on_sell(symbol)

依赖约束（architecture §5）：
    risk 可依赖 commons + market + portfolio，不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass

from qs.commons.types import Symbol

__all__ = ["StopLossConfig", "StopLossManager"]


@dataclass(frozen=True)
class StopLossConfig:
    """止损止盈配置。"""

    stop_loss_pct: float = 0.05  # 固定止损（5%）
    take_profit_pct: float = 0.10  # 固定止盈（10%）
    trailing_stop_pct: float = 0.03  # 移动止盈（3%）
    use_trailing: bool = True  # True=移动止盈，False=固定止盈


@dataclass
class _PositionStop:
    """单持仓的止损止盈跟踪状态。"""

    entry_price: float
    highest_price: float
    quantity: int


class StopLossManager:
    """止损止盈管理器。

    跟踪每个持仓的入场价和最高价，在止损/止盈条件触发时返回信号。
    策略负责调用 on_buy/on_sell/check，不需要修改引擎。
    """

    def __init__(self, config: StopLossConfig | None = None) -> None:
        self._config = config or StopLossConfig()
        self._positions: dict[Symbol, _PositionStop] = {}

    def on_buy(self, symbol: Symbol, price: float, quantity: int) -> None:
        """买入成交后记录状态。"""
        self._positions[symbol] = _PositionStop(
            entry_price=price,
            highest_price=price,
            quantity=quantity,
        )

    def on_sell(self, symbol: Symbol) -> None:
        """卖出清仓后清理状态。"""
        self._positions.pop(symbol, None)

    def check(self, symbol: Symbol, high: float, low: float) -> str | None:
        """检查是否触发止损/止盈。

        Args:
            symbol: 标的代码。
            high: 当前 bar 最高价。
            low: 当前 bar 最低价。

        Returns:
            "stop_loss" / "take_profit" / "trailing_stop" 或 None。
        """
        pos = self._positions.get(symbol)
        if pos is None:
            return None

        # 更新最高价
        if high > pos.highest_price:
            pos.highest_price = high

        cfg = self._config

        # 1. 固定止损（最高优先级）
        stop_price = pos.entry_price * (1 - cfg.stop_loss_pct)
        if low <= stop_price:
            return "stop_loss"

        # 2. 移动止盈或固定止盈
        if cfg.use_trailing:
            trail_stop = pos.highest_price * (1 - cfg.trailing_stop_pct)
            # 只有盈利时才触发移动止盈
            if pos.highest_price > pos.entry_price and low <= trail_stop:
                return "trailing_stop"
        else:
            tp_price = pos.entry_price * (1 + cfg.take_profit_pct)
            if high >= tp_price:
                return "take_profit"

        return None

    def stop_price(self, symbol: Symbol) -> float | None:
        """当前止损价。

        Returns:
            止损价位，无持仓时返回 None。
        """
        pos = self._positions.get(symbol)
        if pos is None:
            return None
        return pos.entry_price * (1 - self._config.stop_loss_pct)
