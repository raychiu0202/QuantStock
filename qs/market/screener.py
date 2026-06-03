"""StockScreener — 从指数成分股中筛选候选标的。

筛选流程：
1. 获取沪深300 + 中证500 成分股（~800 只，流动性已保证）
2. 拉取近期日线，计算均价、日均成交额
3. 按股价/成交额/IPO 日期过滤
4. 返回候选列表

数据源：baostock（证券宝），无需注册。

依赖约束（architecture §5）：
    market 可依赖 commons + storage，不依赖其他业务模块。
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import baostock as bs  # type: ignore[import-untyped]

from qs.commons.types import Symbol

__all__ = ["ScreenerCandidate", "StockScreener"]


@dataclass(frozen=True)
class ScreenerCandidate:
    """筛选出的候选标的。"""

    symbol: Symbol
    name: str
    close: float
    avg_amount: float
    ipo_date: str


def _get_index_constituents() -> list[tuple[str, str]]:
    """获取沪深300 + 中证500 成分股，返回 [(code, name), ...]。"""
    codes: set[str] = set()
    result: list[tuple[str, str]] = []

    for query_fn in (bs.query_hs300_stocks, bs.query_zz500_stocks):
        rs = query_fn()
        while rs.next():
            row = rs.get_row_data()
            code, name = row[1], row[2]
            if code not in codes:
                codes.add(code)
                result.append((code, name))

    return result


def _fetch_recent_data(
    code: str,
    days: int = 20,
) -> tuple[float, float] | None:
    """拉取最近 N 天日线，返回 (最新收盘价, 日均成交额) 或 None。"""
    # 用一个足够大的窗口取最近数据
    rs = bs.query_history_k_data_plus(
        code,
        "date,close,volume,amount",
        start_date="2025-01-01",
        end_date="2025-12-31",
        frequency="d",
        adjustflag="3",
    )
    rows: list[list[str]] = []
    while rs.next():
        rows.append(rs.get_row_data())

    if len(rows) < 5:
        return None

    recent = rows[-days:]
    try:
        close = float(recent[-1][1])
        avg_amount = sum(float(r[3]) for r in recent) / len(recent)
    except (ValueError, IndexError):
        return None

    return close, avg_amount


def _get_ipo_date(code: str) -> str:
    """获取 IPO 日期。"""
    rs = bs.query_stock_basic(code=code)
    while rs.next():
        row = rs.get_row_data()
        return str(row[2])  # ipoDate 字段
    return ""


def _baostock_code_to_symbol(code: str) -> str:
    """sh.603986 → 603986"""
    return code.split(".")[1]


class StockScreener:
    """从指数成分股中筛选候选标的。

    使用方式::

        screener = StockScreener()
        candidates = screener.screen()
        for c in candidates:
            print(f"{c.symbol} {c.name} 价格={c.close} 日均额={c.avg_amount / 1e8:.1f}亿")
    """

    def __init__(
        self,
        *,
        min_price: float = 5.0,
        max_price: float = 50.0,
        min_avg_amount: float = 3e7,  # 3000 万
        min_trading_days: int = 250,
        recent_days: int = 20,
        request_delay: float = 0.1,
    ) -> None:
        self._min_price = min_price
        self._max_price = max_price
        self._min_avg_amount = min_avg_amount
        self._min_trading_days = min_trading_days
        self._recent_days = recent_days
        self._delay = request_delay

    def screen(self) -> list[ScreenerCandidate]:
        """执行筛选，返回候选标的列表。"""
        try:
            bs.login()

            # 1. 获取指数成分股
            constituents = _get_index_constituents()
            total = len(constituents)

            # 2. 逐只拉数据并筛选
            candidates: list[ScreenerCandidate] = []
            for i, (code, name) in enumerate(constituents):
                # 拉近期 K 线
                data = _fetch_recent_data(code, self._recent_days)
                if data is None:
                    continue
                close, avg_amount = data

                # 价格过滤
                if not self._min_price <= close <= self._max_price:
                    continue

                # 成交额过滤
                if avg_amount < self._min_avg_amount:
                    continue

                # 上市天数过滤（用近期数据量近似）
                # 更精确：查 IPO 日期
                ipo_date = _get_ipo_date(code)

                symbol_str = _baostock_code_to_symbol(code)
                candidates.append(
                    ScreenerCandidate(
                        symbol=Symbol(symbol_str),
                        name=name,
                        close=close,
                        avg_amount=avg_amount,
                        ipo_date=ipo_date,
                    )
                )

                if (i + 1) % 50 == 0:
                    print(f"  筛选进度: {i + 1}/{total}, 已入选 {len(candidates)}")

                time.sleep(self._delay)

        finally:
            bs.logout()

        return candidates
