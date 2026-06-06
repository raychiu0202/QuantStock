"""信号服务数据类型定义。

依赖约束（architecture §5）：
    signal 可依赖 commons + market + strategy + risk + storage + factor + ml。
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = [
    "BuySignal",
    "SellSignal",
    "Holding",
    "HoldingStatus",
    "DailySignalReport",
    "SignalConfig",
]


@dataclass(frozen=True)
class Holding:
    """用户持仓记录。"""

    symbol: str
    entry_price: float
    quantity: int
    entry_date: str


@dataclass(frozen=True)
class BuySignal:
    """买入信号。"""

    symbol: str
    name: str
    score: float
    rank: int
    reason: str
    suggested_quantity: int
    suggested_price: float
    stop_loss_price: float
    position_pct: float


@dataclass(frozen=True)
class SellSignal:
    """卖出信号。"""

    symbol: str
    name: str
    reason: str
    quantity: int
    current_price: float
    entry_price: float
    pnl_pct: float


@dataclass(frozen=True)
class HoldingStatus:
    """持仓监控状态。"""

    symbol: str
    name: str
    entry_price: float
    current_price: float
    pnl_pct: float
    stop_loss_price: float
    status: str  # "safe" / "warning" / "danger"


@dataclass(frozen=True)
class DailySignalReport:
    """每日信号报告。"""

    date: str
    market_regime: str
    suggested_position_pct: float
    buy_signals: list[BuySignal]
    sell_signals: list[SellSignal]
    holdings_status: list[HoldingStatus]


@dataclass
class SignalConfig:
    """信号服务配置。"""

    universe: str = "hs300"
    n_stocks: int = 5
    stop_loss_pct: float = 0.05
    trailing_stop_pct: float = 0.03
    take_profit_pct: float = 0.15
    position_sizing_method: str = "fixed_pct"
    fixed_position_pct: float = 0.15
    total_position_limit: float = 0.8
    model_type: str = "lightgbm"
    index_code: str = "000300"

    def to_dict(self) -> dict[str, object]:
        """序列化为 JSON 字典。"""
        return {
            "universe": self.universe,
            "n_stocks": self.n_stocks,
            "stop_loss_pct": self.stop_loss_pct,
            "trailing_stop_pct": self.trailing_stop_pct,
            "take_profit_pct": self.take_profit_pct,
            "position_sizing_method": self.position_sizing_method,
            "fixed_position_pct": self.fixed_position_pct,
            "total_position_limit": self.total_position_limit,
            "model_type": self.model_type,
            "index_code": self.index_code,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> SignalConfig:
        """从 JSON 字典反序列化。"""
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}

        def _str(key: str, default: str) -> str:
            return str(known.get(key, default))

        def _int(key: str, default: int) -> int:
            return int(known.get(key, default))  # type: ignore[call-overload]

        def _float(key: str, default: float) -> float:
            return float(known.get(key, default))  # type: ignore[arg-type]

        return cls(
            universe=_str("universe", "hs300"),
            n_stocks=_int("n_stocks", 5),
            stop_loss_pct=_float("stop_loss_pct", 0.05),
            trailing_stop_pct=_float("trailing_stop_pct", 0.03),
            take_profit_pct=_float("take_profit_pct", 0.15),
            position_sizing_method=_str("position_sizing_method", "fixed_pct"),
            fixed_position_pct=_float("fixed_position_pct", 0.15),
            total_position_limit=_float("total_position_limit", 0.8),
            model_type=_str("model_type", "lightgbm"),
            index_code=_str("index_code", "000300"),
        )
