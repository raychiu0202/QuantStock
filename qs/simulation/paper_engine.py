"""模拟盘引擎 — 日线级别信号扫描。

对历史数据热身到最新状态，在最新 K 线上产生交易信号。
适合 A 股日线策略：每日收盘后扫描一次，推送当日信号。

Phase 3：新增 scan_bars() 支持外部传入 bars，与 Environment 集成。
保留 scan_symbol()/scan_all() 向后兼容。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime

from qs.commons.types import Symbol
from qs.market.feed import ParquetDataFeed
from qs.market.types import MarketData, Timeframe
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.view import PortfolioView
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath
from qs.strategy.base import Strategy

__all__ = ["PaperSignal", "PaperEngine"]


@dataclass(frozen=True)
class PaperSignal:
    """模拟盘信号（值对象）。"""

    symbol: str
    strategy: str
    direction: str  # "buy" / "sell"
    quantity: int
    reason: str
    price: float
    timestamp: datetime
    scanned_at: datetime


class PaperEngine:
    """模拟盘引擎：热身历史数据，输出最新交易信号。

    使用方式::

        engine = PaperEngine(
            strategy_factory=CombinedStrategy,
            strategy_name="双策略组合",
        )
        signals = engine.scan_symbol("600549", "2023-01-01", "2025-12-31")

        # 或使用外部 bars
        signals = engine.scan_bars(bars)
    """

    def __init__(
        self,
        strategy_factory: Callable[[], Strategy],
        strategy_name: str,
        *,
        initial_cash: float = 100000.0,
    ) -> None:
        self._strategy_factory = strategy_factory
        self._strategy_name = strategy_name
        self._initial_cash = initial_cash

    def scan_bars(self, bars: list[MarketData]) -> list[PaperSignal]:
        """对给定的 bars 做热身，返回最后一根 bar 产生的信号。

        Args:
            bars: 按时间排序的 MarketData 列表。

        Returns:
            最后一根 bar 产生的信号列表。
        """
        if not bars:
            return []

        strat = self._strategy_factory()
        portfolio = Portfolio.create(initial_cash=self._initial_cash)
        strat._portfolio_view = PortfolioView(portfolio)
        strat.on_start()

        last_bar = bars[-1]
        latest_signals: list[PaperSignal] = []

        for bar in bars:
            portfolio.update_market_price(bar.symbol, bar.close)
            strat._current_bar = bar
            strat.on_bar(bar)
            signals = strat.drain_signals()

            if bar is last_bar:
                for sig in signals:
                    direction = "buy" if sig.quantity > 0 else "sell"
                    latest_signals.append(
                        PaperSignal(
                            symbol=str(sig.symbol),
                            strategy=self._strategy_name,
                            direction=direction,
                            quantity=abs(sig.quantity),
                            reason=sig.reason,
                            price=bar.close,
                            timestamp=sig.timestamp,
                            scanned_at=datetime.now(),
                        )
                    )

        strat.on_finish()
        return latest_signals

    def scan_symbol(self, symbol: str, start: str, end: str) -> list[PaperSignal]:
        """扫描单个标的，返回最后一根 K 线产生的信号。

        全量热身后只保留最后一根 bar 的信号。
        """
        bars = self._load_bars(symbol, start, end)
        return self.scan_bars(bars)

    def _load_bars(self, symbol: str, start: str, end: str) -> list[MarketData]:
        """加载标的的 K 线数据。"""
        paths = StoragePath()
        store = ParquetStore()
        sym = Symbol(symbol)
        data_path = paths.raw_parquet(sym, "day")
        if not data_path.exists():
            return []

        feed = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)
        bars = list(feed)
        if not bars:
            return []

        start_d = date.fromisoformat(start)
        end_d = date.fromisoformat(end)
        return [b for b in bars if start_d <= b.timestamp.date() <= end_d]

    def scan_all(self, symbols: list[str], start: str, end: str) -> list[PaperSignal]:
        """扫描所有标的，聚合信号。"""
        all_signals: list[PaperSignal] = []
        for sym in symbols:
            try:
                sigs = self.scan_symbol(sym, start, end)
                all_signals.extend(sigs)
            except Exception:
                continue
        return all_signals
