"""权重分配方案单元测试。"""

from qs.commons.types import Symbol
from qs.portfolio.weights import equal_weight, inverse_volatility, risk_parity

_SYM_A = Symbol("600519")
_SYM_B = Symbol("000858")
_SYM_C = Symbol("002415")


class TestEqualWeight:
    def test_three_symbols(self) -> None:
        """3 个品种各 1/3。"""
        w = equal_weight([_SYM_A, _SYM_B, _SYM_C])
        assert len(w) == 3
        assert abs(sum(w.values()) - 1.0) < 1e-9
        assert abs(w[_SYM_A] - 1 / 3) < 1e-9

    def test_single_symbol(self) -> None:
        """1 个品种权重 1.0。"""
        w = equal_weight([_SYM_A])
        assert w[_SYM_A] == 1.0

    def test_empty(self) -> None:
        """空列表返回空 dict。"""
        assert equal_weight([]) == {}


class TestInverseVolatility:
    def test_higher_vol_gets_lower_weight(self) -> None:
        """高波动品种权重更低。"""
        prices = {
            _SYM_A: [100, 101, 100, 101, 100],  # 低波动
            _SYM_B: [100, 110, 90, 110, 90],  # 高波动
        }
        w = inverse_volatility(prices)
        assert w[_SYM_A] > w[_SYM_B]

    def test_weights_sum_to_one(self) -> None:
        """权重总和为 1。"""
        prices = {
            _SYM_A: [100, 102, 101, 103, 105],
            _SYM_B: [50, 51, 49, 52, 53],
        }
        w = inverse_volatility(prices)
        assert abs(sum(w.values()) - 1.0) < 1e-9

    def test_same_volatility_equal_weights(self) -> None:
        """相同波动率 → 等权。"""
        prices = {
            _SYM_A: [100, 101, 100, 101, 100],
            _SYM_B: [200, 202, 200, 202, 200],
        }
        w = inverse_volatility(prices)
        assert abs(w[_SYM_A] - w[_SYM_B]) < 1e-6

    def test_single_symbol(self) -> None:
        """1 个品种权重 1.0。"""
        prices = {_SYM_A: [100, 101, 100, 101]}
        w = inverse_volatility(prices)
        assert w[_SYM_A] == 1.0

    def test_three_symbols(self) -> None:
        """3 个品种都能正确分配。"""
        prices = {
            _SYM_A: [100, 101, 100, 101, 100],
            _SYM_B: [50, 52, 48, 52, 50],
            _SYM_C: [200, 205, 195, 205, 200],
        }
        w = inverse_volatility(prices)
        assert len(w) == 3
        assert abs(sum(w.values()) - 1.0) < 1e-9
        assert all(v > 0 for v in w.values())


class TestRiskParity:
    def test_weights_sum_to_one(self) -> None:
        """权重总和为 1。"""
        prices = {
            _SYM_A: [100, 102, 101, 103, 105, 104, 106, 108, 107, 109],
            _SYM_B: [50, 51, 49, 52, 53, 51, 54, 52, 55, 53],
        }
        w = risk_parity(prices)
        assert abs(sum(w.values()) - 1.0) < 1e-6

    def test_equal_risk_contribution(self) -> None:
        """各品种风险贡献接近相等。"""
        # 使用差异化的价格模式避免共线
        import math

        prices = {
            _SYM_A: [100 * math.exp(0.0001 * i + 0.02 * math.sin(i * 0.5)) for i in range(60)],
            _SYM_B: [50 * math.exp(0.0002 * i + 0.04 * math.cos(i * 0.3)) for i in range(60)],
            _SYM_C: [200 * math.exp(0.00005 * i + 0.03 * math.sin(i * 0.7 + 1)) for i in range(60)],
        }
        w = risk_parity(prices)
        # 用权重和协方差验证风险贡献
        syms = sorted(prices.keys())
        n = len(syms)

        # 计算收益率
        rets = {}
        for sym in syms:
            p = prices[sym]
            rets[sym] = [(p[i] / p[i - 1] - 1) for i in range(1, len(p))]

        min_len = min(len(r) for r in rets.values())
        for sym in syms:
            rets[sym] = rets[sym][:min_len]

        # 协方差矩阵
        means = {sym: sum(r) / len(r) for sym, r in rets.items()}
        cov = {}
        for i, a in enumerate(syms):
            for j, b in enumerate(syms):
                ra = rets[a]
                rb = rets[b]
                cov[(i, j)] = (
                    sum((ra[k] - means[a]) * (rb[k] - means[b]) for k in range(min_len)) / min_len
                )

        # 风险贡献
        wl = [w[s] for s in syms]
        port_var = sum(wl[i] * sum(wl[j] * cov[(i, j)] for j in range(n)) for i in range(n))
        if port_var > 0:
            rc = []
            for i in range(n):
                marginal = sum(wl[j] * cov[(i, j)] for j in range(n))
                rc.append(wl[i] * marginal / port_var)

            # 各品种风险贡献应接近 1/N
            target = 1.0 / n
            for r in rc:
                assert abs(r - target) < 0.05, f"风险贡献 {r:.4f} 偏离目标 {target:.4f}"

    def test_higher_vol_gets_lower_weight(self) -> None:
        """高波动品种在风险平价中权重更低。"""
        # 构造明显不同的波动率
        prices = {
            _SYM_A: [100] * 20,  # 零波动
            _SYM_B: [100 + (5 if i % 2 == 0 else -5) for i in range(20)],  # 高波动
        }
        # 零波动的品种会导致问题，需要非零波动
        prices[_SYM_A] = [100 + (0.1 if i % 2 == 0 else -0.1) for i in range(20)]
        w = risk_parity(prices)
        assert w[_SYM_A] > w[_SYM_B]

    def test_single_symbol(self) -> None:
        """1 个品种权重 1.0。"""
        prices = {_SYM_A: [100, 101, 100, 101]}
        w = risk_parity(prices)
        assert w[_SYM_A] == 1.0

    def test_all_positive(self) -> None:
        """所有权重为正。"""
        prices = {
            _SYM_A: [100 + i * 0.5 + (1 if i % 2 == 0 else -0.3) for i in range(20)],
            _SYM_B: [50 + i * 0.3 + (2 if i % 3 == 0 else -1) for i in range(20)],
            _SYM_C: [200 + i * 0.2 + (1.5 if i % 2 == 0 else -0.8) for i in range(20)],
        }
        w = risk_parity(prices)
        for v in w.values():
            assert v > 0
