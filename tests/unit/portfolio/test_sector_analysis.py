"""行业暴露分析单元测试。"""

from qs.commons.types import Symbol
from qs.market.sector import SectorClassifier
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.sector_analysis import SectorAnalysis

_SYM_A = Symbol("600519")  # 食品饮料
_SYM_B = Symbol("000858")  # 食品饮料
_SYM_C = Symbol("002415")  # 电子
_SYM_D = Symbol("300750")  # 电力设备
_SYM_E = Symbol("601318")  # 非银金融


def _make_portfolio() -> Portfolio:
    """构造有 3 个行业暴露的组合。"""
    pf = Portfolio.create(initial_cash=200000.0)
    # 买入 4 个品种（数量均为 100 的整数倍）
    pf.apply_trade(_trade(1, _SYM_A, "buy", 100.0, 500, 15.0))  # 50000 → 食品饮料
    pf.apply_trade(_trade(2, _SYM_B, "buy", 50.0, 600, 9.0))  # 30000 → 食品饮料
    pf.apply_trade(_trade(3, _SYM_C, "buy", 40.0, 300, 3.6))  # 12000 → 电子
    pf.apply_trade(_trade(4, _SYM_D, "buy", 20.0, 200, 0.6))  # 4000 → 电力设备
    # 更新市价
    for sym, price in [
        (_SYM_A, 110.0),
        (_SYM_B, 55.0),
        (_SYM_C, 42.0),
        (_SYM_D, 25.0),
    ]:
        pf.update_market_price(sym, price)
    return pf


def _trade(tid: int, sym: Symbol, side: str, price: float, qty: int, comm: float):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from qs.portfolio.trade import Trade

    return Trade(
        tid,
        datetime(2024, 1, 1, tzinfo=ZoneInfo("Asia/Shanghai")),
        sym,
        side,
        price,
        qty,
        comm,
        0.0,
    )


class TestSectorAnalysis:
    def test_sector_weights(self) -> None:
        """行业权重分布正确。"""
        pf = _make_portfolio()
        classifier = SectorClassifier()
        analysis = SectorAnalysis(pf, classifier)
        report = analysis.report()

        # 检查行业分布
        assert "食品饮料" in report.sector_weights
        assert "电子" in report.sector_weights
        assert "电力设备" in report.sector_weights

        # 权重总和为 1
        total = sum(report.sector_weights.values())
        assert abs(total - 1.0) < 1e-6

    def test_food_beverage_dominant(self) -> None:
        """食品饮料占比最高（茅台+五粮液）。"""
        pf = _make_portfolio()
        classifier = SectorClassifier()
        analysis = SectorAnalysis(pf, classifier)
        report = analysis.report()

        # 食品饮料应该是最大行业
        assert report.max_sector == "食品饮料"
        assert report.max_sector_weight > 0.5

    def test_num_sectors(self) -> None:
        """覆盖 3 个行业。"""
        pf = _make_portfolio()
        classifier = SectorClassifier()
        analysis = SectorAnalysis(pf, classifier)
        report = analysis.report()

        assert report.num_sectors == 3

    def test_hhi(self) -> None:
        """集中度指标 HHI 在合理范围。"""
        pf = _make_portfolio()
        classifier = SectorClassifier()
        analysis = SectorAnalysis(pf, classifier)
        report = analysis.report()

        # HHI: 1/N = 1/3 ≈ 0.333 为完全均匀；1.0 为完全集中
        assert 0.0 < report.hhi <= 1.0

    def test_empty_portfolio(self) -> None:
        """空组合返回空报告。"""
        pf = Portfolio.create(initial_cash=100000.0)
        classifier = SectorClassifier()
        analysis = SectorAnalysis(pf, classifier)
        report = analysis.report()

        assert report.num_sectors == 0
        assert report.hhi == 0.0

    def test_sector_breakdown_symbols(self) -> None:
        """每个行业下的品种列表正确。"""
        pf = _make_portfolio()
        classifier = SectorClassifier()
        analysis = SectorAnalysis(pf, classifier)
        report = analysis.report()

        # 食品饮料应该有 2 个品种
        food_sym = report.sector_symbols.get("食品饮料", [])
        assert len(food_sym) == 2
        assert _SYM_A in food_sym
        assert _SYM_B in food_sym

    def test_format_text(self) -> None:
        """文本格式化输出。"""
        pf = _make_portfolio()
        classifier = SectorClassifier()
        analysis = SectorAnalysis(pf, classifier)
        report = analysis.report()
        text = analysis.format_report(report)
        assert "食品饮料" in text
        assert "HHI" in text

    def test_vs_sector_limit(self) -> None:
        """检查是否超过行业权重上限。"""
        pf = _make_portfolio()
        classifier = SectorClassifier()
        analysis = SectorAnalysis(pf, classifier)
        report = analysis.report()

        # 40% 上限下食品饮料应该超标
        violations = report.violations(max_sector_weight=0.40)
        assert len(violations) > 0
        assert any("食品饮料" in v for v in violations)
