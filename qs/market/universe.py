"""股票池管理 — Universe ABC + IndexUniverse + CustomUniverse。

支持从 akshare 获取沪深 300 / 中证 500 成分股，也支持自定义股票列表。

依赖约束：
    market 可依赖 commons + storage，不依赖其他业务模块。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import akshare  # type: ignore[import-untyped]

from qs.commons.types import Symbol

__all__ = ["Universe", "IndexUniverse", "CustomUniverse", "HS300", "ZZ500"]

# akshare 指数代码 → 中文名
_INDEX_NAMES: dict[str, str] = {
    "000300": "沪深300",
    "000905": "中证500",
    "000016": "上证50",
    "000903": "中证100",
}


class Universe(ABC):
    """股票池抽象基类。"""

    @abstractmethod
    def symbols(self) -> list[Symbol]:
        """返回股票池内的所有标的代码。"""

    @property
    @abstractmethod
    def name(self) -> str:
        """股票池名称。"""

    @property
    def size(self) -> int:
        """股票数量。"""
        return len(self.symbols())


class IndexUniverse(Universe):
    """指数成分股股票池。

    从 akshare 的 ``index_stock_cons_csindex`` 接口获取最新成分股。

    Args:
        index_code: 指数代码，如 "000300"（沪深300）、"000905"（中证500）。
    """

    def __init__(self, index_code: str) -> None:
        if not index_code or len(index_code) != 6:
            raise ValueError(f"无效指数代码: {index_code!r}，需要 6 位数字")
        self._index_code = index_code
        self._symbols: list[Symbol] | None = None

    @property
    def index_code(self) -> str:
        return self._index_code

    @property
    def name(self) -> str:
        return _INDEX_NAMES.get(self._index_code, f"指数{self._index_code}")

    def symbols(self) -> list[Symbol]:
        """获取指数成分股列表（带缓存）。"""
        if self._symbols is not None:
            return self._symbols

        df = akshare.index_stock_cons_csindex(symbol=self._index_code)
        codes = df["成分券代码"].tolist()
        self._symbols = [Symbol(str(c)) for c in codes]
        return self._symbols

    def invalidate_cache(self) -> None:
        """清除缓存，下次调用 symbols() 时重新获取。"""
        self._symbols = None


class CustomUniverse(Universe):
    """自定义股票列表。

    Args:
        symbol_list: 标的代码列表。
        universe_name: 股票池名称（默认 "自定义"）。
    """

    def __init__(
        self,
        symbol_list: list[str] | list[Symbol],
        universe_name: str = "自定义",
    ) -> None:
        self._symbols = [Symbol(str(s)) for s in symbol_list]
        self._name = universe_name

    @property
    def name(self) -> str:
        return self._name

    def symbols(self) -> list[Symbol]:
        return list(self._symbols)


# ---- 预定义股票池 ----


def HS300() -> IndexUniverse:
    """沪深 300 成分股。"""
    return IndexUniverse("000300")


def ZZ500() -> IndexUniverse:
    """中证 500 成分股。"""
    return IndexUniverse("000905")
