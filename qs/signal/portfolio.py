"""用户持仓管理 — 读写 signal/portfolio.json。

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
            return [
                Holding(
                    symbol=str(it.get("symbol", "")),
                    entry_price=float(it.get("entry_price", 0)),  # type: ignore[arg-type]
                    quantity=int(it.get("quantity", 0)),  # type: ignore[call-overload]
                    entry_date=str(it.get("entry_date", "")),
                )
                for it in items
            ]
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            return []

    def add(self, symbol: str, price: float, quantity: int, date: str) -> None:
        """添加持仓（如果已存在则更新）。"""
        holdings = self.load()
        # 如果已存在同一标的，先移除旧的
        holdings = [h for h in holdings if h.symbol != symbol]
        holdings.append(
            Holding(symbol=symbol, entry_price=price, quantity=quantity, entry_date=date)
        )
        self._save(holdings)

    def remove(self, symbol: str) -> bool:
        """移除持仓。返回 True 表示找到并移除，False 表示不存在。"""
        holdings = self.load()
        new_holdings = [h for h in holdings if h.symbol != symbol]
        if len(new_holdings) == len(holdings):
            return False
        self._save(new_holdings)
        return True

    def _save(self, holdings: list[Holding]) -> None:
        """保存持仓到 JSON 文件。"""
        self._dir.mkdir(parents=True, exist_ok=True)
        data = [
            {
                "symbol": h.symbol,
                "entry_price": h.entry_price,
                "quantity": h.quantity,
                "entry_date": h.entry_date,
            }
            for h in holdings
        ]
        self._path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
