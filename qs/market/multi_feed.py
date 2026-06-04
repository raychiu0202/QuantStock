"""MultiDataFeed — 多品种数据合并器。

合并 N 个 DataFeed，按日期排序交替 yield bar。
同一交易日内，所有品种的 bar 按固定顺序产出。

用于多品种组合回测：引擎逐 bar 处理，PortfolioStrategy 按 symbol 路由。

使用方式::

    feed = MultiDataFeed(
        {
            Symbol("600519"): ParquetDataFeed(...),
            Symbol("000858"): ParquetDataFeed(...),
        }
    )
    for bar in feed:
        # bar 是普通 MarketData，来自不同 symbol
        ...
"""

from __future__ import annotations

from collections.abc import Iterator

from qs.commons.types import Symbol
from qs.market.feed import DataFeed
from qs.market.types import MarketData

__all__ = ["MultiDataFeed"]


class MultiDataFeed(DataFeed):
    """多品种数据合并器。

    预加载所有 feed 的 bar，按日期排序，同一日内按 symbol 顺序产出。
    某品种某日无数据（停牌）则跳过该品种。
    """

    symbol = Symbol("MULTI")  # 兼容 DataFeed.symbol 属性

    def __init__(self, feeds: dict[Symbol, DataFeed]) -> None:
        self._feeds = feeds
        self._symbols = sorted(feeds.keys())

    def __iter__(self) -> Iterator[MarketData]:
        """按日期交替 yield 所有品种的 bar。"""
        # 预加载所有 bar
        symbol_bars: dict[Symbol, list[MarketData]] = {}
        for sym, feed in self._feeds.items():
            symbol_bars[sym] = list(feed)

        if not symbol_bars:
            return

        # 按日期分桶
        from collections import defaultdict

        daily: dict[str, list[MarketData]] = defaultdict(list)
        for sym in self._symbols:
            for bar in symbol_bars.get(sym, []):
                date_key = str(bar.timestamp.date())
                daily[date_key].append(bar)

        # 按日期排序，依次 yield
        for date_key in sorted(daily.keys()):
            yield from daily[date_key]
