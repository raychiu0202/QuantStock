"""CorrelationMatrix — 品种间相关性矩阵计算。

计算多个品种日收益率之间的皮尔逊相关系数。
相关性低（< 0.3）的品种组合能更好分散风险。

依赖约束（architecture §5）：
    portfolio 可依赖 commons + market，不依赖其他业务模块。

使用方式::

    from qs.portfolio.correlation import CorrelationMatrix
    from qs.commons.types import Symbol

    prices = {
        Symbol("600519"): [100, 102, 101, 103, 105],
        Symbol("000858"): [50, 51, 49, 52, 53],
    }
    cm = CorrelationMatrix(prices)
    print(cm.matrix)
    print(cm.get(Symbol("600519"), Symbol("000858")))  # 0.85
"""

from __future__ import annotations

from qs.commons.types import Symbol

__all__ = ["CorrelationMatrix"]


def _daily_returns(prices: list[float]) -> list[float]:
    """将价格序列转为日收益率序列。"""
    if len(prices) < 2:
        return []
    return [(prices[i] / prices[i - 1] - 1) for i in range(1, len(prices))]


def _mean(values: list[float]) -> float:
    """计算均值。"""
    if not values:
        return 0.0
    return sum(values) / len(values)


def _std(values: list[float]) -> float:
    """计算标准差（总体标准差）。"""
    if len(values) < 2:
        return 0.0
    m = _mean(values)
    variance = sum((v - m) ** 2 for v in values) / len(values)
    return float(variance**0.5)


def _pearson(x: list[float], y: list[float]) -> float:
    """计算皮尔逊相关系数。"""
    if len(x) != len(y) or len(x) < 2:
        return 0.0
    n = len(x)
    mx, my = _mean(x), _mean(y)
    cov = sum((x[i] - mx) * (y[i] - my) for i in range(n)) / n
    sx, sy = _std(x), _std(y)
    if sx == 0 or sy == 0:
        return 0.0
    return cov / (sx * sy)


class CorrelationMatrix:
    """品种间相关性矩阵。

    接收 dict[Symbol, price_series]，计算日收益率相关系数矩阵。
    """

    def __init__(self, prices: dict[Symbol, list[float]]) -> None:
        """初始化并计算相关性矩阵。

        Args:
            prices: 每个品种的价格序列（按时间排序）。
        """
        self._symbols = sorted(prices.keys())
        self._returns: dict[Symbol, list[float]] = {
            sym: _daily_returns(p) for sym, p in prices.items()
        }
        self._matrix: dict[tuple[Symbol, Symbol], float] = {}
        self._compute()

    def _compute(self) -> None:
        """计算所有品种对的相关系数。"""
        for a in self._symbols:
            for b in self._symbols:
                ra = self._returns.get(a, [])
                rb = self._returns.get(b, [])
                # 对齐长度（取较短序列）
                min_len = min(len(ra), len(rb))
                if min_len < 2:
                    self._matrix[(a, b)] = 0.0
                else:
                    self._matrix[(a, b)] = _pearson(ra[:min_len], rb[:min_len])

    def get(self, a: Symbol, b: Symbol) -> float:
        """获取两个品种的相关系数。"""
        return self._matrix.get((a, b), 0.0)

    @property
    def symbols(self) -> list[Symbol]:
        """参与计算的品种列表（排序后）。"""
        return list(self._symbols)

    @property
    def matrix(self) -> dict[tuple[Symbol, Symbol], float]:
        """完整的相关系数矩阵。"""
        return dict(self._matrix)

    def to_table(self) -> list[list[float]]:
        """返回 N×N 的二维列表（方便展示）。"""
        return [[self._matrix.get((a, b), 0.0) for b in self._symbols] for a in self._symbols]

    def find_most_correlated(self, top: int = 5) -> list[tuple[Symbol, Symbol, float]]:
        """找出相关性最高的品种对。

        Args:
            top: 返回前 N 对。

        Returns:
            [(symbol_a, symbol_b, correlation)] 按相关性降序。
        """
        pairs: list[tuple[Symbol, Symbol, float]] = []
        seen: set[tuple[Symbol, Symbol]] = set()
        for (a, b), corr in self._matrix.items():
            if a != b and (b, a) not in seen:
                seen.add((a, b))
                pairs.append((a, b, corr))
        pairs.sort(key=lambda x: -abs(x[2]))
        return pairs[:top]

    def average_correlation(self) -> float:
        """计算平均相关系数（不含自相关）。"""
        pairs = []
        seen: set[tuple[Symbol, Symbol]] = set()
        for (a, b), corr in self._matrix.items():
            if a != b and (b, a) not in seen:
                seen.add((a, b))
                pairs.append(corr)
        if not pairs:
            return 0.0
        return sum(pairs) / len(pairs)
