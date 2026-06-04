"""CorrelationMatrix 单元测试。"""

from qs.commons.types import Symbol
from qs.portfolio.correlation import CorrelationMatrix

_SYM_A = Symbol("600519")
_SYM_B = Symbol("000858")
_SYM_C = Symbol("601318")


class TestCorrelationBasic:
    def test_perfect_positive(self) -> None:
        """完全正相关 = 1.0。"""
        prices = {
            _SYM_A: [100, 110, 120, 130, 140],
            _SYM_B: [50, 55, 60, 65, 70],  # 完全同步
        }
        cm = CorrelationMatrix(prices)
        corr = cm.get(_SYM_A, _SYM_B)
        assert abs(corr - 1.0) < 0.01

    def test_perfect_negative(self) -> None:
        """完全负相关 ≈ -1.0。"""
        # A 涨跌交替: +10% / -5% / +10% / -5%
        # B 反向交替: -5% / +10% / -5% / +10%
        prices = {
            _SYM_A: [100, 110, 104.5, 114.95, 109.2],
            _SYM_B: [100, 95, 104.5, 99.275, 109.2],
        }
        cm = CorrelationMatrix(prices)
        corr = cm.get(_SYM_A, _SYM_B)
        assert corr < -0.9  # 强负相关

    def test_self_correlation_is_one(self) -> None:
        """自身相关 = 1.0。"""
        prices = {_SYM_A: [100, 105, 110, 108, 112]}
        cm = CorrelationMatrix(prices)
        assert abs(cm.get(_SYM_A, _SYM_A) - 1.0) < 0.01

    def test_uncorrelated(self) -> None:
        """无明显相关。"""
        # A: 持续上涨，B: 随机波动
        prices = {
            _SYM_A: [100, 105, 110, 115, 120, 125, 130, 135],
            _SYM_B: [100, 103, 98, 104, 97, 105, 96, 106],
        }
        cm = CorrelationMatrix(prices)
        corr = cm.get(_SYM_A, _SYM_B)
        assert abs(corr) < 0.7  # 不强相关即可

    def test_symmetric(self) -> None:
        """correlation(A, B) == correlation(B, A)。"""
        prices = {
            _SYM_A: [100, 105, 103, 108, 106],
            _SYM_B: [50, 52, 51, 54, 53],
        }
        cm = CorrelationMatrix(prices)
        assert abs(cm.get(_SYM_A, _SYM_B) - cm.get(_SYM_B, _SYM_A)) < 0.001


class TestEdgeCases:
    def test_single_price(self) -> None:
        """只有 1 个价格点 → 0。"""
        prices = {_SYM_A: [100], _SYM_B: [50]}
        cm = CorrelationMatrix(prices)
        assert cm.get(_SYM_A, _SYM_B) == 0.0

    def test_different_lengths(self) -> None:
        """不同长度取较短对齐。"""
        prices = {
            _SYM_A: [100, 101, 102, 103, 104, 105],
            _SYM_B: [50, 50.5, 51],  # 只有 3 个
        }
        cm = CorrelationMatrix(prices)
        corr = cm.get(_SYM_A, _SYM_B)
        assert -1.0 <= corr <= 1.0

    def test_three_symbols(self) -> None:
        """3 个品种的矩阵。"""
        prices = {
            _SYM_A: [100, 105, 110, 115, 120],
            _SYM_B: [50, 52.5, 55, 57.5, 60],  # 与 A 完全同步
            _SYM_C: [100, 95, 104.5, 99.275, 109.2],  # 与 A 弱相关
        }
        cm = CorrelationMatrix(prices)
        assert abs(cm.get(_SYM_A, _SYM_B) - 1.0) < 0.01
        # A-C 相关性应低于 A-B
        assert cm.get(_SYM_A, _SYM_C) < cm.get(_SYM_A, _SYM_B)


class TestUtilities:
    def test_to_table(self) -> None:
        """to_table 返回 N×N 二维列表。"""
        prices = {
            _SYM_A: [100, 105, 110, 115, 120],
            _SYM_B: [50, 52, 54, 56, 58],
        }
        cm = CorrelationMatrix(prices)
        table = cm.to_table()
        assert len(table) == 2
        assert len(table[0]) == 2
        assert abs(table[0][0] - 1.0) < 0.01  # 对角线 = 1

    def test_find_most_correlated(self) -> None:
        """找相关性最高的品种对。"""
        prices = {
            _SYM_A: [100, 105, 110, 115, 120],
            _SYM_B: [50, 52.5, 55, 57.5, 60],  # 与 A 强相关
            _SYM_C: [200, 195, 190, 200, 195],  # 与 A 弱相关
        }
        cm = CorrelationMatrix(prices)
        top = cm.find_most_correlated(top=2)
        assert len(top) <= 2
        # A-B 应该是相关性最高的
        assert top[0][0] == _SYM_A or top[0][1] == _SYM_A

    def test_average_correlation(self) -> None:
        """平均相关系数。"""
        prices = {
            _SYM_A: [100, 105, 110],
            _SYM_B: [50, 52.5, 55],
        }
        cm = CorrelationMatrix(prices)
        avg = cm.average_correlation()
        assert -1.0 <= avg <= 1.0

    def test_symbols_sorted(self) -> None:
        """品种列表有序。"""
        prices = {
            _SYM_A: [100, 105, 110],
            _SYM_B: [50, 52, 54],
        }
        cm = CorrelationMatrix(prices)
        syms = cm.symbols
        assert syms == sorted(syms)
