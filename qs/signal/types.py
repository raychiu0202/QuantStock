"""信号服务数据类型定义。

依赖约束（architecture §5）：
    signal 可依赖 commons + market + strategy + risk + storage + factor + ml。
"""

from __future__ import annotations

from dataclasses import dataclass

from qs.strategy.builtin.trend_follow import DEFAULT_UNIVERSE

__all__ = [
    "SymbolAction",
    "Holding",
    "DailySignalReport",
    "SignalConfig",
]


@dataclass
class Holding:
    """用户持仓记录（含策略状态，随每日信号更新）。"""

    symbol: str
    entry_price: float
    quantity: int
    entry_date: str
    initial_quantity: int = 0
    initial_stop_distance: float = 0.0
    stop_price: float = 0.0
    avg_cost: float = 0.0
    highest_high: float = 0.0
    added: bool = False
    reduced: bool = False
    below_ma20_count: int = 0


@dataclass(frozen=True)
class SymbolAction:
    """单只标的的每日动作建议。"""

    symbol: str
    name: str
    state: str  # 空仓 / 持有
    action: str  # entry / add / reduce / exit / hold / none
    quantity: int
    price: float
    stop_price: float
    reason: str
    score: float = 0.0
    volume_ratio: float = 0.0
    potential: float = 0.0


@dataclass(frozen=True)
class DailySignalReport:
    """每日信号报告。"""

    date: str
    data_date: str
    market_regime: str
    position_cap: float
    capital: float
    equity: float
    actions: list[SymbolAction]


@dataclass
class SignalConfig:
    """信号服务配置。"""

    symbols: tuple[str, ...] = DEFAULT_UNIVERSE
    capital: float = 100_000.0
    risk_per_trade: float = 0.005
    max_positions: int = 5
    index_symbol: str = "510300"
    data_dir: str = "data/raw"

    def to_dict(self) -> dict[str, object]:
        """序列化为 JSON 字典。"""
        return {
            "symbols": list(self.symbols),
            "capital": self.capital,
            "risk_per_trade": self.risk_per_trade,
            "max_positions": self.max_positions,
            "index_symbol": self.index_symbol,
            "data_dir": self.data_dir,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> SignalConfig:
        """从 JSON 字典反序列化；未知字段忽略，缺失字段用默认值。"""
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}

        raw_symbols = known.get("symbols")
        symbols = (
            tuple(str(s) for s in raw_symbols)
            if isinstance(raw_symbols, list) and raw_symbols
            else DEFAULT_UNIVERSE
        )
        return cls(
            symbols=symbols,
            capital=float(known.get("capital", 100_000.0)),  # type: ignore[arg-type]
            risk_per_trade=float(known.get("risk_per_trade", 0.005)),  # type: ignore[arg-type]
            max_positions=int(known.get("max_positions", 5)),  # type: ignore[call-overload]
            index_symbol=str(known.get("index_symbol", "510300")),
            data_dir=str(known.get("data_dir", "data/raw")),
        )
