"""用户持仓管理 — 读写 signal/portfolio.json。

持仓除买入信息外，还保存策略状态（初始止损、移动止损、最高价、
是否已加仓/减仓等），供每日信号按回测同一套规则继续管理。

依赖约束（architecture §5）：
    signal 可依赖 commons + market + strategy + risk + storage + factor + ml。
"""

from __future__ import annotations

import json
from pathlib import Path

from qs.signal.types import Holding

__all__ = ["PortfolioManager"]

_DEFAULT_PORTFOLIO_DIR = Path("signal")


class PortfolioManager:
    """用户持仓管理——读写 signal/portfolio.json。

    文件不存在时按空仓处理（返回空列表），不会报错。
    """

    def __init__(self, portfolio_dir: Path | None = None) -> None:
        self._dir = portfolio_dir if portfolio_dir is not None else _DEFAULT_PORTFOLIO_DIR
        self._path = self._dir / "portfolio.json"

    @property
    def path(self) -> Path:
        """持仓文件路径。"""
        return self._path

    def load(self) -> list[Holding]:
        """读取持仓。文件不存在或为空则返回空列表。"""
        if not self._path.exists():
            return []
        try:
            text = self._path.read_text(encoding="utf-8").strip()
            if not text:
                return []
            items: list[dict[str, object]] = json.loads(text)
            return [self._from_dict(it) for it in items]
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            return []

    def add(self, symbol: str, price: float, quantity: int, date: str) -> None:
        """添加持仓（如果已存在则覆盖）。"""
        holdings = [h for h in self.load() if h.symbol != symbol]
        holdings.append(
            Holding(symbol=symbol, entry_price=price, quantity=quantity, entry_date=date)
        )
        self.save(holdings)

    def remove(self, symbol: str) -> bool:
        """移除持仓。返回 True 表示找到并移除，False 表示不存在。"""
        holdings = self.load()
        new_holdings = [h for h in holdings if h.symbol != symbol]
        if len(new_holdings) == len(holdings):
            return False
        self.save(new_holdings)
        return True

    def save(self, holdings: list[Holding]) -> None:
        """保存持仓到 JSON 文件。"""
        self._dir.mkdir(parents=True, exist_ok=True)
        data = [self._to_dict(h) for h in holdings]
        self._path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    @staticmethod
    def _from_dict(it: dict[str, object]) -> Holding:
        return Holding(
            symbol=str(it.get("symbol", "")),
            entry_price=float(it.get("entry_price", 0)),  # type: ignore[arg-type]
            quantity=int(it.get("quantity", 0)),  # type: ignore[call-overload]
            entry_date=str(it.get("entry_date", "")),
            initial_quantity=int(it.get("initial_quantity", 0)),  # type: ignore[call-overload]
            initial_stop_distance=float(it.get("initial_stop_distance", 0)),  # type: ignore[arg-type]
            stop_price=float(it.get("stop_price", 0)),  # type: ignore[arg-type]
            avg_cost=float(it.get("avg_cost", 0)),  # type: ignore[arg-type]
            highest_high=float(it.get("highest_high", 0)),  # type: ignore[arg-type]
            added=bool(it.get("added", False)),
            reduced=bool(it.get("reduced", False)),
            below_ma20_count=int(it.get("below_ma20_count", 0)),  # type: ignore[call-overload]
        )

    @staticmethod
    def _to_dict(h: Holding) -> dict[str, object]:
        return {
            "symbol": h.symbol,
            "entry_price": h.entry_price,
            "quantity": h.quantity,
            "entry_date": h.entry_date,
            "initial_quantity": h.initial_quantity,
            "initial_stop_distance": h.initial_stop_distance,
            "stop_price": h.stop_price,
            "avg_cost": h.avg_cost,
            "highest_high": h.highest_high,
            "added": h.added,
            "reduced": h.reduced,
            "below_ma20_count": h.below_ma20_count,
        }
