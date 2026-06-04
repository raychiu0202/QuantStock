"""LiveFeed — 实时行情数据源。

使用 baostock 获取近实时日线数据，供模拟盘使用。
Phase 3：新增 LiveDataFeed，实现 DataFeed 接口。

依赖约束（architecture §5）：
    market 可依赖 commons，不依赖其他业务模块。
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from qs.commons.types import Symbol
from qs.market.types import MarketData, Timeframe

__all__ = ["LiveDataFeed", "LiveQuote", "LiveFeed"]

_SHANGHAI = ZoneInfo("Asia/Shanghai")


@dataclass(frozen=True)
class LiveQuote:
    """实时行情快照。"""

    symbol: str
    name: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: float
    timestamp: str  # YYYY-MM-DD HH:MM:SS


class LiveFeed:
    """实时行情数据源。

    使用方式::

        feed = LiveFeed()
        quote = feed.get_quote("600549")
        print(quote.close, quote.volume)

        # 批量获取
        quotes = feed.get_quotes(["600549", "000858"])
    """

    def __init__(self) -> None:
        self._baostock_logged_in = False

    def _ensure_login(self) -> None:
        """确保 baostock 已登录。"""
        if not self._baostock_logged_in:
            import baostock as bs

            bs.login()
            self._baostock_logged_in = True

    def _to_baostock_code(self, symbol: str) -> str:
        """将标的代码转为 baostock 格式。"""
        sym = symbol.replace(".SH", "").replace(".SZ", "")
        if sym.startswith("6") or sym.startswith("5"):
            return f"sh.{sym}"
        return f"sz.{sym}"

    def get_quote(self, symbol: str) -> LiveQuote | None:
        """获取单只标的的最新行情。

        Args:
            symbol: 标的代码（如 "600549"）。

        Returns:
            LiveQuote 或 None（获取失败时）。
        """
        self._ensure_login()
        import baostock as bs

        code = self._to_baostock_code(symbol)
        # 获取最近一根日线
        rs = bs.query_history_k_data_plus(
            code,
            "date,open,high,low,close,volume,amount",
            start_date="2025-01-01",
            frequency="d",
            adjustflag="3",
        )

        rows = []
        while rs.error_code == "0" and rs.next():
            rows.append(rs.get_row_data())

        if not rows:
            return None

        # 取最后一行（最新）
        row = rows[-1]
        try:
            return LiveQuote(
                symbol=symbol,
                name="",  # baostock 日线不含名称
                open=float(row[1]) if row[1] else 0.0,
                high=float(row[2]) if row[2] else 0.0,
                low=float(row[3]) if row[3] else 0.0,
                close=float(row[4]) if row[4] else 0.0,
                volume=float(row[5]) if row[5] else 0.0,
                amount=float(row[6]) if row[6] else 0.0,
                timestamp=row[0],
            )
        except (ValueError, IndexError):
            return None

    def get_quotes(self, symbols: list[str]) -> list[LiveQuote]:
        """批量获取行情。"""
        results = []
        for sym in symbols:
            q = self.get_quote(sym)
            if q is not None:
                results.append(q)
        return results

    def close(self) -> None:
        """关闭连接。"""
        if self._baostock_logged_in:
            import baostock as bs

            bs.logout()
            self._baostock_logged_in = False


class LiveDataFeed:
    """实时行情 Feed，将 LiveQuote 转为 DataFeed 迭代器接口。

    供 Paper/Live 模式使用。轮询 LiveFeed 获取最新 bar，
    当 bar 日期变化时 yield 新的 MarketData。

    使用方式::

        feed = LiveDataFeed(Symbol("600519"))
        for bar in feed:
            strategy.on_bar(bar)
            # bar 是标准 MarketData 对象
    """

    def __init__(self, symbol: Symbol, interval: int = 60) -> None:
        """初始化实时 Feed。

        Args:
            symbol: 标的代码。
            interval: 轮询间隔（秒），默认 60。
        """
        self._symbol = symbol
        self._interval = interval
        self._feed = LiveFeed()
        self._last_date: str = ""

    def __iter__(self) -> Iterator[MarketData]:
        """轮询实时行情，产出 MarketData。

        当获取到新日期的 bar 时 yield，同一天不重复产出。
        当 close() 被调用或获取失败时停止。
        """
        import time

        while True:
            try:
                quote = self._feed.get_quote(str(self._symbol))
            except Exception:
                break

            if quote is None:
                import time

                time.sleep(self._interval)
                continue

            # 只在日期变化时产出
            if quote.timestamp[:10] != self._last_date:
                self._last_date = quote.timestamp[:10]
                parts = quote.timestamp[:10].split("-")
                ts = datetime(
                    int(parts[0]),
                    int(parts[1]),
                    int(parts[2]),
                    tzinfo=_SHANGHAI,
                )
                yield MarketData(
                    symbol=self._symbol,
                    timestamp=ts,
                    timeframe=Timeframe.DAY,
                    open=quote.open,
                    high=quote.high,
                    low=quote.low,
                    close=quote.close,
                    volume=quote.volume,
                )

            import time

            time.sleep(self._interval)

    def latest(self) -> MarketData | None:
        """获取最新 bar（单次查询，不轮询）。

        Returns:
            MarketData 或 None。
        """
        quote = self._feed.get_quote(str(self._symbol))
        if quote is None:
            return None

        parts = quote.timestamp[:10].split("-")
        ts = datetime(
            int(parts[0]),
            int(parts[1]),
            int(parts[2]),
            tzinfo=_SHANGHAI,
        )
        return MarketData(
            symbol=self._symbol,
            timestamp=ts,
            timeframe=Timeframe.DAY,
            open=quote.open,
            high=quote.high,
            low=quote.low,
            close=quote.close,
            volume=quote.volume,
        )

    def close(self) -> None:
        """关闭底层连接。"""
        self._feed.close()
