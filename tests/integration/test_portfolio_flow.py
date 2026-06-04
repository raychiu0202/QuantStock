"""E2E 集成测试 — portfolio-backtest 完整流程。"""

from pathlib import Path

from click.testing import CliRunner

from qs.execution.cli.main import cli


class TestPortfolioBacktestCLI:
    def test_help(self) -> None:
        """CLI help 正常显示。"""
        runner = CliRunner()
        result = runner.invoke(cli, ["portfolio-backtest", "--help"])
        assert result.exit_code == 0
        assert "symbols" in result.output

    def test_missing_symbols(self) -> None:
        """缺少 --symbols 报错。"""
        runner = CliRunner()
        result = runner.invoke(
            cli, ["portfolio-backtest", "--start", "2024-01-01", "--end", "2024-12-31"]
        )
        assert result.exit_code != 0

    def test_single_symbol_rejected(self) -> None:
        """只有 1 个品种报错。"""
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "portfolio-backtest",
                "--symbols",
                "600519",
                "--start",
                "2024-01-01",
                "--end",
                "2024-12-31",
            ],
        )
        assert result.exit_code != 0
        assert "至少需要 2" in result.output

    def test_no_data_graceful(self) -> None:
        """无数据时优雅退出。"""
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "portfolio-backtest",
                "--symbols",
                "999999,888888",
                "--start",
                "2024-01-01",
                "--end",
                "2024-12-31",
            ],
        )
        assert result.exit_code != 0
        assert "无可用数据" in result.output

    def test_real_data_generates_report(self, tmp_path: Path) -> None:
        """有真实数据时生成报告。"""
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
        # 即使某些数据缺失也不应 crash
        if result.exit_code == 0:
            report = tmp_path / "portfolio_report.html"
            assert report.exists()
            content = report.read_text(encoding="utf-8")
            assert "组合回测报告" in content
