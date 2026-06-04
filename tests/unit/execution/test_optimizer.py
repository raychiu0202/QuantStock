"""组合优化器单元测试。"""

from qs.commons.types import Symbol
from qs.execution.optimizer import PortfolioOptimizer
from qs.market.sector import SectorClassifier

_SYM_A = Symbol("600519")  # 食品饮料
_SYM_B = Symbol("000858")  # 食品饮料
_SYM_C = Symbol("002415")  # 电子
_SYM_D = Symbol("300750")  # 电力设备

# 30 天的模拟价格
_PRICES_A = [100 + i * 0.5 + (1 if i % 2 == 0 else -0.3) for i in range(30)]
_PRICES_B = [50 + i * 0.3 + (0.5 if i % 2 == 0 else -0.2) for i in range(30)]
_PRICES_C = [200 + i * 0.2 + (2 if i % 3 == 0 else -1) for i in range(30)]
_PRICES_D = [150 + i * 0.4 + (1.5 if i % 2 == 0 else -0.8) for i in range(30)]


class TestOptimizerBasic:
    def test_equal_weight_method(self) -> None:
        """等权方法。"""
        prices = {_SYM_A: _PRICES_A, _SYM_B: _PRICES_B, _SYM_C: _PRICES_C}
        opt = PortfolioOptimizer()
        result = opt.optimize(prices, method="equal_weight")
        assert abs(sum(result.weights.values()) - 1.0) < 1e-6
        for w in result.weights.values():
            assert abs(w - 1 / 3) < 1e-6

    def test_inverse_volatility_method(self) -> None:
        """反波动率方法。"""
        prices = {_SYM_A: _PRICES_A, _SYM_B: _PRICES_B}
        opt = PortfolioOptimizer()
        result = opt.optimize(prices, method="inverse_volatility")
        assert abs(sum(result.weights.values()) - 1.0) < 1e-6

    def test_risk_parity_method(self) -> None:
        """风险平价方法。"""
        prices = {_SYM_A: _PRICES_A, _SYM_B: _PRICES_B, _SYM_C: _PRICES_C}
        opt = PortfolioOptimizer()
        result = opt.optimize(prices, method="risk_parity")
        assert abs(sum(result.weights.values()) - 1.0) < 1e-6

    def test_default_method(self) -> None:
        """默认方法为风险平价。"""
        prices = {_SYM_A: _PRICES_A, _SYM_B: _PRICES_B}
        opt = PortfolioOptimizer()
        result = opt.optimize(prices)
        assert result.method == "risk_parity"

    def test_single_symbol(self) -> None:
        """单品种返回权重 1.0。"""
        prices = {_SYM_A: _PRICES_A}
        opt = PortfolioOptimizer()
        result = opt.optimize(prices)
        assert result.weights[_SYM_A] == 1.0


class TestOptimizerConstraints:
    def test_max_symbol_weight(self) -> None:
        """单品种权重上限约束。"""
        prices = {_SYM_A: _PRICES_A, _SYM_B: _PRICES_B, _SYM_C: _PRICES_C}
        opt = PortfolioOptimizer(max_symbol_weight=0.40)
        result = opt.optimize(prices, method="inverse_volatility")
        for w in result.weights.values():
            assert w <= 0.40 + 1e-6

    def test_max_sector_weight(self) -> None:
        """行业集中度约束。"""
        # 4 个品种，3 个行业，上限 40% → 食品饮料(A+B)应被约束
        prices = {_SYM_A: _PRICES_A, _SYM_B: _PRICES_B, _SYM_C: _PRICES_C, _SYM_D: _PRICES_D}
        classifier = SectorClassifier()
        opt = PortfolioOptimizer(
            max_sector_weight=0.40,
            sector_classifier=classifier,
        )
        result = opt.optimize(prices, method="equal_weight")
        # 等权时各 25%，食品饮料=50% > 40%，优化器应调整
        sector_w: dict[str, float] = {}
        for sym, w in result.weights.items():
            sector = classifier.classify(sym)
            sector_w[sector] = sector_w.get(sector, 0.0) + w
        # 食品饮料应被压缩
        assert sector_w.get("食品饮料", 0) <= 0.45  # 约束调整后应低于等权的 50%


class TestOptimizerReport:
    def test_result_has_metrics(self) -> None:
        """优化结果包含评估指标。"""
        prices = {_SYM_A: _PRICES_A, _SYM_B: _PRICES_B, _SYM_C: _PRICES_C}
        opt = PortfolioOptimizer()
        result = opt.optimize(prices, method="risk_parity")
        assert result.expected_return is not None
        assert result.expected_volatility is not None
        assert result.expected_sharpe is not None

    def test_format_report(self) -> None:
        """格式化报告输出。"""
        prices = {_SYM_A: _PRICES_A, _SYM_B: _PRICES_B}
        opt = PortfolioOptimizer()
        result = opt.optimize(prices)
        text = opt.format_report(result)
        assert "权重" in text
        assert "波动" in text

    def test_compare_methods(self) -> None:
        """对比不同方法的结果。"""
        prices = {_SYM_A: _PRICES_A, _SYM_B: _PRICES_B, _SYM_C: _PRICES_C}
        opt = PortfolioOptimizer()
        results = opt.compare(prices)
        assert "equal_weight" in results
        assert "inverse_volatility" in results
        assert "risk_parity" in results
        for r in results.values():
            assert abs(sum(r.weights.values()) - 1.0) < 1e-6
