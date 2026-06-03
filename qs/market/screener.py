"""StockScreener — 从指数成分股中筛选适合趋势策略的候选标的。

筛选流程：
1. 获取沪深300 + 中证500 成分股（~800 只，流动性已保证）
2. 拉取近期日线，计算波动率、振幅、趋势斜率等特征
3. 多维过滤：股价/成交额/波动率/趋势强度
4. 返回候选列表（按趋势得分排序）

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
    volatility: float
    trend_slope: float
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


def _fetch_stock_features(
    code: str,
    lookback_days: int = 60,
) -> dict[str, float] | None:
    """拉取近期日线并计算特征值。

    返回 dict 含: close, avg_amount, volatility, trend_slope, price_range
    """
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

    if len(rows) < lookback_days:
        return None

    recent = rows[-lookback_days:]
    try:
        closes = [float(r[1]) for r in recent]
        amounts = [float(r[3]) for r in recent]
    except (ValueError, IndexError):
        return None

    close = closes[-1]
    avg_amount = sum(amounts) / len(amounts)

    # 波动率：日收益率标准差
    daily_returns = [(closes[i] - closes[i - 1]) / closes[i - 1] for i in range(1, len(closes))]
    if not daily_returns:
        return None
    mean_ret = sum(daily_returns) / len(daily_returns)
    volatility = (sum((r - mean_ret) ** 2 for r in daily_returns) / len(daily_returns)) ** 0.5

    # 趋势斜率：(末段均价 - 前段均价) / 前段均价
    mid = len(closes) // 2
    front_avg = sum(closes[:mid]) / mid
    back_avg = sum(closes[mid:]) / (len(closes) - mid)
    trend_slope = (back_avg - front_avg) / front_avg if front_avg > 0 else 0.0

    return {
        "close": close,
        "avg_amount": avg_amount,
        "volatility": volatility,
        "trend_slope": trend_slope,
    }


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
    """从指数成分股中筛选适合趋势策略的候选标的。

    使用方式::

        screener = StockScreener()
        candidates = screener.screen()
        for c in candidates:
            print(f"{c.symbol} {c.name} 波动={c.volatility:.4f} 趋势={c.trend_slope:.1%}")
    """

    def __init__(
        self,
        *,
        min_price: float = 5.0,
        max_price: float = 50.0,
        min_avg_amount: float = 3e7,  # 3000 万
        min_volatility: float = 0.020,  # 日波动率下限
        min_trend_slope: float = 0.10,  # 趋势斜率下限 10%
        lookback_days: int = 60,
        request_delay: float = 0.1,
    ) -> None:
        self._min_price = min_price
        self._max_price = max_price
        self._min_avg_amount = min_avg_amount
        self._min_volatility = min_volatility
        self._min_trend_slope = min_trend_slope
        self._lookback_days = lookback_days
        self._delay = request_delay

    def screen(self) -> list[ScreenerCandidate]:
        """执行筛选，返回候选标的列表（按趋势斜率降序）。"""
        try:
            bs.login()

            constituents = _get_index_constituents()
            total = len(constituents)

            candidates: list[ScreenerCandidate] = []
            for i, (code, name) in enumerate(constituents):
                features = _fetch_stock_features(code, self._lookback_days)
                if features is None:
                    continue

                # 价格过滤
                if not self._min_price <= features["close"] <= self._max_price:
                    continue

                # 成交额过滤
                if features["avg_amount"] < self._min_avg_amount:
                    continue

                # 波动率过滤
                if features["volatility"] < self._min_volatility:
                    continue

                # 趋势斜率过滤
                if features["trend_slope"] < self._min_trend_slope:
                    continue

                ipo_date = _get_ipo_date(code)
                symbol_str = _baostock_code_to_symbol(code)
                candidates.append(
                    ScreenerCandidate(
                        symbol=Symbol(symbol_str),
                        name=name,
                        close=features["close"],
                        avg_amount=features["avg_amount"],
                        volatility=features["volatility"],
                        trend_slope=features["trend_slope"],
                        ipo_date=ipo_date,
                    )
                )

                if (i + 1) % 50 == 0:
                    print(f"  筛选进度: {i + 1}/{total}, 已入选 {len(candidates)}")

                time.sleep(self._delay)

        finally:
            bs.logout()

        # 按趋势斜率降序排列
        candidates.sort(key=lambda c: c.trend_slope, reverse=True)
        return candidates
