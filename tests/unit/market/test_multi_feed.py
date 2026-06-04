"""MultiDataFeed 单元测试。"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from qs.commons.types import Symbol
from qs.market.multi_feed import MultiDataFeed
from qs.market.types import MarketData, Timeframe

_TZ = ZoneInfo("Asia/Shanghai")
_SYM_A = Symbol("600519")
_SYM_B = Symbol("000858")


def _bar(symbol: Symbol, day: int, close: float) -> MarketData:
    ts = datetime(2024, 1, 1, tzinfo=_TZ) + timedelta(days=day)
    return MarketData(
        timestamp=ts,
        symbol=symbol,
        timeframe=Timeframe.DAY,
        open=close,
        high=close * 1.01,
        low=close * 0.99,
        close=close,
        volume=1000,
    )


class _SimpleFeed:
    """测试用简单 feed。"""

    symbol: Symbol

    def __init__(self, symbol: Symbol, bars: list[MarketData]) -> None:
        self.symbol = symbol
        self._bars = bars

    def __iter__(self):
        return iter(self._bars)


class TestMultiDataFeed:
    def test_empty(self) -> None:
        feed = MultiDataFeed({})
        assert list(feed) == []

    def test_single_symbol(self) -> None:
        bars = [_bar(_SYM_A, 0, 100), _bar(_SYM_A, 1, 105)]
        feed = MultiDataFeed({_SYM_A: _SimpleFeed(_SYM_A, bars)})
        result = list(feed)
        assert len(result) == 2
        assert result[0].symbol == _SYM_A
        assert result[1].symbol == _SYM_A

    def test_two_symbols_interleaved(self) -> None:
        """同一日的两个品种 bar 紧挨着产出。"""
        bars_a = [_bar(_SYM_A, 0, 100), _bar(_SYM_A, 1, 105)]
        bars_b = [_bar(_SYM_B, 0, 50), _bar(_SYM_B, 1, 52)]
        feed = MultiDataFeed(
            {
                _SYM_A: _SimpleFeed(_SYM_A, bars_a),
                _SYM_B: _SimpleFeed(_SYM_B, bars_b),
            }
        )
        result = list(feed)
        # Day 0: B(000858) then A(600519); Day 1: B then A (sorted order)
        assert len(result) == 4
        assert result[0].symbol == _SYM_B  # day 0, sorted first
        assert result[1].symbol == _SYM_A  # day 0
        assert result[2].symbol == _SYM_B  # day 1
        assert result[3].symbol == _SYM_A  # day 1

    def test_missing_bar_for_one_symbol(self) -> None:
        """某品种某日无数据时跳过。"""
        bars_a = [_bar(_SYM_A, 0, 100), _bar(_SYM_A, 1, 105), _bar(_SYM_A, 2, 110)]
        bars_b = [_bar(_SYM_B, 0, 50), _bar(_SYM_B, 2, 55)]  # 缺 day 1
        feed = MultiDataFeed(
            {
                _SYM_A: _SimpleFeed(_SYM_A, bars_a),
                _SYM_B: _SimpleFeed(_SYM_B, bars_b),
            }
        )
        result = list(feed)
        # Day 0: B + A = 2; Day 1: A only = 1; Day 2: B + A = 2
        assert len(result) == 5
        assert result[0].symbol == _SYM_B  # day 0, sorted first
        assert result[1].symbol == _SYM_A
        assert result[2].symbol == _SYM_A  # day 1, B missing
        assert result[3].symbol == _SYM_B  # day 2
        assert result[4].symbol == _SYM_A

    def test_sorted_by_date(self) -> None:
        """产出顺序严格按日期递增。"""
        bars_a = [_bar(_SYM_A, 5, 100), _bar(_SYM_A, 1, 95), _bar(_SYM_A, 3, 97)]
        feed = MultiDataFeed({_SYM_A: _SimpleFeed(_SYM_A, bars_a)})
        result = list(feed)
        dates = [b.timestamp.date() for b in result]
        assert dates == sorted(dates)
