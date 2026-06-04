"""因子分析报告测试。"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from qs.factor.analysis.correlation import RedundantPair
from qs.factor.analysis.ic import ICSeries
from qs.factor.analysis.quantile import QuantileResult
from qs.factor.analysis.report import FactorAnalysisReporter


@pytest.fixture()
def ic_results() -> list[ICSeries]:
    return [
        ICSeries(factor_name="momentum_20d", ic_values=pd.Series([0.05, 0.04, 0.06])),
        ICSeries(factor_name="rsi_14d", ic_values=pd.Series([0.01, -0.01, 0.02])),
    ]


@pytest.fixture()
def quantile_results() -> list[QuantileResult]:
    return [
        QuantileResult(
            factor_name="momentum_20d",
            n_quantiles=5,
            returns_by_q={0: -0.01, 1: 0.0, 2: 0.01, 3: 0.02, 4: 0.03},
            spread=0.04,
        ),
    ]


@pytest.fixture()
def redundant_pairs() -> list[RedundantPair]:
    return [
        RedundantPair(factor_a="momentum_20d", factor_b="momentum_60d", correlation=0.85),
    ]


class TestFactorAnalysisReporter:
    def test_generate_html(
        self,
        tmp_path: Path,
        ic_results: list[ICSeries],
        quantile_results: list[QuantileResult],
        redundant_pairs: list[RedundantPair],
    ) -> None:
        reporter = FactorAnalysisReporter()
        output = tmp_path / "report.html"
        result = reporter.generate_html(ic_results, quantile_results, redundant_pairs, output)
        assert result.exists()
        content = result.read_text(encoding="utf-8")
        assert "因子分析报告" in content
        assert "momentum_20d" in content
        assert "grade-A" in content
        assert "0.04" in content  # spread
        assert "0.85" in content  # correlation

    def test_generate_html_empty(self, tmp_path: Path) -> None:
        reporter = FactorAnalysisReporter()
        output = tmp_path / "empty.html"
        reporter.generate_html([], [], [], output)
        assert output.exists()

    def test_generate_text(
        self,
        ic_results: list[ICSeries],
        quantile_results: list[QuantileResult],
        redundant_pairs: list[RedundantPair],
    ) -> None:
        reporter = FactorAnalysisReporter()
        text = reporter.generate_text(ic_results, quantile_results, redundant_pairs)
        assert "因子分析报告" in text
        assert "momentum_20d" in text
        assert "IC均值" in text
        assert "多空收益" in text
        assert "冗余因子" in text

    def test_generate_text_no_redundant(
        self,
        ic_results: list[ICSeries],
        quantile_results: list[QuantileResult],
    ) -> None:
        reporter = FactorAnalysisReporter()
        text = reporter.generate_text(ic_results, quantile_results, [])
        assert "冗余因子" not in text
