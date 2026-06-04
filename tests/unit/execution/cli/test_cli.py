"""T7.2.1~T7.2.2: CLI 单元测试。"""

from __future__ import annotations

from click.testing import CliRunner

from qs.execution.cli.main import cli


class TestCLIGroup:
    def test_help(self) -> None:
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "download" in result.output
        assert "run-backtest" in result.output

    def test_version(self) -> None:
        runner = CliRunner()
        result = runner.invoke(cli, ["--version"])
        assert result.exit_code == 0
        assert "0.1.0" in result.output


class TestDownloadCommand:
    def test_help(self) -> None:
        runner = CliRunner()
        result = runner.invoke(cli, ["download", "--help"])
        assert result.exit_code == 0
        assert "--symbol" in result.output
        assert "--start" in result.output
        assert "--end" in result.output

    def test_missing_required_args(self) -> None:
        runner = CliRunner()
        result = runner.invoke(cli, ["download"])
        assert result.exit_code != 0


class TestRunBacktestCommand:
    def test_help(self) -> None:
        runner = CliRunner()
        result = runner.invoke(cli, ["run-backtest", "--help"])
        assert result.exit_code == 0
        assert "--symbol" in result.output
        assert "--strategy" in result.output
        assert "--fast" in result.output
        assert "--slow" in result.output
        assert "--cash" in result.output

    def test_missing_required_args(self) -> None:
        runner = CliRunner()
        result = runner.invoke(cli, ["run-backtest"])
        assert result.exit_code != 0


class TestPaperTradeCommand:
    def test_help(self) -> None:
        runner = CliRunner()
        result = runner.invoke(cli, ["paper-trade", "--help"])
        assert result.exit_code == 0
        assert "--symbols" in result.output
        assert "--strategy" in result.output
        assert "--cash" in result.output

    def test_missing_required_args(self) -> None:
        runner = CliRunner()
        result = runner.invoke(cli, ["paper-trade"])
        assert result.exit_code != 0


class TestLiveTradeCommand:
    def test_help(self) -> None:
        runner = CliRunner()
        result = runner.invoke(cli, ["live-trade", "--help"])
        assert result.exit_code == 0
        assert "--symbols" in result.output
        assert "--strategy" in result.output
        assert "--cash" in result.output

    def test_missing_required_args(self) -> None:
        runner = CliRunner()
        result = runner.invoke(cli, ["live-trade"])
        assert result.exit_code != 0
