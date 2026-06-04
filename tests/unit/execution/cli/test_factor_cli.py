"""因子/ML CLI 测试。"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from click.testing import CliRunner

from qs.execution.cli.main import cli


@pytest.fixture()
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture()
def data_with_factors(tmp_path: Path) -> Path:
    """创建含因子的测试数据。"""
    import numpy as np

    np.random.seed(42)
    n = 130
    close = 10.0 + np.cumsum(np.random.randn(n) * 0.1)
    df = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=n).strftime("%Y-%m-%d"),
            "open": close - 0.05,
            "high": close + 0.15,
            "low": close - 0.15,
            "close": close,
            "volume": [100000.0] * n,
        }
    )
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    raw_path = raw_dir / "600519_day.parquet"
    df.to_parquet(raw_path, index=False)
    return tmp_path


class TestFactorCLI:
    def test_factor_group(self, runner: CliRunner) -> None:
        result = runner.invoke(cli, ["factor", "--help"])
        assert result.exit_code == 0
        assert "compute" in result.output
        assert "analyze" in result.output

    def test_factor_compute_no_data(self, runner: CliRunner) -> None:
        result = runner.invoke(cli, ["factor", "compute", "--symbol", "999999"])
        assert result.exit_code != 0

    def test_factor_analyze_no_data(self, runner: CliRunner) -> None:
        result = runner.invoke(cli, ["factor", "analyze", "--symbol", "999999"])
        assert result.exit_code != 0


class TestMLCLI:
    def test_ml_group(self, runner: CliRunner) -> None:
        result = runner.invoke(cli, ["ml", "--help"])
        assert result.exit_code == 0
        assert "train" in result.output
        assert "predict" in result.output
        assert "backtest" in result.output

    def test_ml_train_no_data(self, runner: CliRunner) -> None:
        result = runner.invoke(cli, ["ml", "train", "--symbol", "999999"])
        assert result.exit_code != 0
