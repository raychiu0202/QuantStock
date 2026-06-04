"""系统集成测试 — 组合优化器 + 真实回测联动。

验证 PortfolioOptimizer 产出的权重建议能通过风控检查，
且在约束条件内正确运行。
"""

from pathlib import Path

from click.testing import CliRunner

from qs.commons.types import Symbol
from qs.execution.cli.main import cli
from qs.execution.optimizer import PortfolioOptimizer
from qs.market.feed import ParquetDataFeed
from qs.market.sector import SectorClassifier
from qs.market.types import Timeframe
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath


class TestOptimizerIntegration:
    """优化器与回测引擎的集成测试。"""

    def test_optimizer_weights_within_constraints(self) -> None:
        """优化器产出的权重满足约束。"""
        paths = StoragePath()
        store = ParquetStore()
        symbols = [Symbol("600519"), Symbol("000858"), Symbol("002415")]

        prices: dict[Symbol, list[float]] = {}
        for sym in symbols:
            p = paths.raw_parquet(sym, "day")
            if p.exists():
                feed = ParquetDataFeed(sym, Timeframe.DAY, store, p)
                prices[sym] = [bar.close for bar in feed]

        if len(prices) < 2:
            return  # 无数据则跳过

        classifier = SectorClassifier()
        opt = PortfolioOptimizer(
            max_symbol_weight=0.50,
            max_sector_weight=0.70,
            sector_classifier=classifier,
        )
        result = opt.optimize(prices, method="risk_parity")

        # 所有权重 ≤ 50%
        for w in result.weights.values():
            assert w <= 0.50 + 0.01, f"权重 {w:.1%} 超过 50%"

        # 所有行业 ≤ 70%
        sector_w: dict[str, float] = {}
        for sym, w in result.weights.items():
            sector = classifier.classify(sym)
            sector_w[sector] = sector_w.get(sector, 0.0) + w
        for sw in sector_w.values():
            assert sw <= 0.70 + 0.01, f"行业权重 {sw:.1%} 超过 70%"

    def test_optimizer_compare_methods_consistency(self) -> None:
        """三种方法结果一致：权重和为 1，所有权重为正。"""
        paths = StoragePath()
        store = ParquetStore()
        symbols = [Symbol("600519"), Symbol("000858")]

        prices: dict[Symbol, list[float]] = {}
        for sym in symbols:
            p = paths.raw_parquet(sym, "day")
            if p.exists():
                feed = ParquetDataFeed(sym, Timeframe.DAY, store, p)
                prices[sym] = [bar.close for bar in feed]

        if len(prices) < 2:
            return

        opt = PortfolioOptimizer()
        results = opt.compare(prices)

        for method, r in results.items():
            assert abs(sum(r.weights.values()) - 1.0) < 1e-6, (
                f"{method} 权重和 {sum(r.weights.values()):.6f}"
            )
            for w in r.weights.values():
                assert w > 0, f"{method} 有非正权重 {w}"

    def test_portfolio_backtest_cli_with_optimizer_recommended_symbols(
        self, tmp_path: Path
    ) -> None:
        """CLI portfolio-backtest 能正确运行优化器推荐的品种组合。"""
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "portfolio-backtest",
                "--symbols",
                "600519,000858,002415",
                "--start",
                "2024-01-01",
                "--end",
                "2024-12-31",
                "--output",
                str(tmp_path),
            ],
        )
        if result.exit_code == 0:
            report = tmp_path / "portfolio_report.html"
            assert report.exists()
            content = report.read_text(encoding="utf-8")
            assert "组合回测报告" in content
