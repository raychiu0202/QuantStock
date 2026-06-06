"""T7.3.3: PositionSizer — 仓位管理模块。

散户喜欢一把梭哈，需要自动计算每笔交易应投入多少资金。
支持三种模式：
1. fixed_pct：每次用固定比例的资金（如 20%）
2. risk_pct：根据止损距离和风险预算计算仓位
3. atr：根据 ATR 波动率动态调整仓位（波动大→仓位小）

使用方式::

    sizer = PositionSizer(PositionSizeConfig(method="atr", risk_per_trade=0.02))
    qty = sizer.calculate(equity=100000.0, price=10.0, atr=0.5)
    # qty = 2000 股

所有结果向下取整到 100 的整数倍（A 股 1 手 = 100 股）。

依赖约束（architecture §5）：
    risk 可依赖 commons + market + portfolio，不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["PositionSizeConfig", "PositionSizer"]

_HUNDRED = 100


@dataclass(frozen=True)
class PositionSizeConfig:
    """仓位管理配置。"""

    method: str = "fixed_pct"  # "fixed_pct" / "risk_pct" / "atr"
    fixed_pct: float = 0.20  # 固定比例（20%）
    risk_per_trade: float = 0.02  # 每笔最大亏损占总权益（2%）
    stop_loss_pct: float = 0.05  # 默认止损比例（5%）
    atr_multiplier: float = 2.0  # ATR 止损距离倍数


class PositionSizer:
    """仓位管理器。

    根据配置的计算方法，返回建议买入数量（股数，100 整数倍）。
    """

    def __init__(self, config: PositionSizeConfig | None = None) -> None:
        self._config = config or PositionSizeConfig()

    def calculate(
        self,
        equity: float,
        price: float,
        atr: float | None = None,
    ) -> int:
        """计算建议买入数量。

        Args:
            equity: 当前总权益。
            price: 当前价格。
            atr: ATR 值（atr 方法必填）。

        Returns:
            建议买入股数（向下取整到 100 的倍数）。
        """
        if price <= 0 or equity <= 0:
            return 0

        cfg = self._config

        if cfg.method == "fixed_pct":
            quantity = equity * cfg.fixed_pct / price
        elif cfg.method == "risk_pct":
            risk_amount = equity * cfg.risk_per_trade
            per_share_risk = price * cfg.stop_loss_pct
            quantity = risk_amount / per_share_risk if per_share_risk > 0 else 0
        elif cfg.method == "atr":
            quantity = self._calc_atr(equity, price, atr, cfg)
        else:
            quantity = equity * cfg.fixed_pct / price

        return int(quantity) // _HUNDRED * _HUNDRED

    def _calc_atr(
        self, equity: float, price: float, atr: float | None, cfg: PositionSizeConfig
    ) -> float:
        """ATR 仓位计算。"""
        risk_amount = equity * cfg.risk_per_trade
        if atr is not None and atr > 0:
            stop_distance = atr * cfg.atr_multiplier
        else:
            # 后备：使用固定止损比例
            stop_distance = price * cfg.stop_loss_pct
        return risk_amount / stop_distance if stop_distance > 0 else 0.0
