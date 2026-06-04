"""集成测试 — 因子管道全流程：数据 → 因子计算 → 存储 → 分析。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from qs.commons.types import Symbol
from qs.factor.analysis.correlation import FactorCorrelation
from qs.factor.analysis.ic import ICAnalyzer
from qs.factor.analysis.report import FactorAnalysisReporter
from qs.factor.builtin import BUILTIN_FACTORS
from qs.factor.engine import FactorEngine
from qs.factor.store import FactorStore


@pytest.fixture()
def ohlcv_df() -> pd.DataFrame:
    """130 日合成数据。"""
    np.random.seed(42)
    n = 130
    close = 10.0 + np.cumsum(np.random.randn(n) * 0.1)
    close = np.maximum(close, 1.0)
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=n).strftime("%Y-%m-%d"),
            "open": close - 0.05,
            "high": close + 0.15,
            "low": close - 0.15,
            "close": close,
            "volume": [100000.0 + i * 100 for i in range(n)],
        }
    )


class TestFactorPipeline:
    """全流程：计算 → 存储 → 加载 → 分析。"""

    def test_full_pipeline(self, ohlcv_df: pd.DataFrame, tmp_path: Path) -> None:
        # 1. 计算所有因子
        engine = FactorEngine(BUILTIN_FACTORS)
        result_df = engine.compute(ohlcv_df)
        assert len(result_df) == len(ohlcv_df)
        assert len(engine.factor_names) == 14

        # 2. 存储
        store = FactorStore(base_dir=tmp_path)
        sym = Symbol("600519")
        saved_path = store.save(result_df, sym, "day")
        assert saved_path.exists()

        # 3. 加载
        loaded = store.load(sym, "day")
        assert len(loaded) == len(ohlcv_df)
        assert "momentum_20d" in loaded.columns
        assert "rsi_14d" in loaded.columns

        # 4. IC 分析
        ic_analyzer = ICAnalyzer(forward_period=20)
        ic_results = []
        factor_cols = [
            c
            for c in loaded.columns
            if c
            not in {
                "date",
                "open",
                "high",
                "low",
                "close",
                "volume",
            }
        ]
        for col in factor_cols:
            ic = ic_analyzer.analyze(loaded[col], loaded["close"])
            ic_results.append(ic)
        assert len(ic_results) == 14

        # 5. 相关性分析
        fc = FactorCorrelation(threshold=0.7)
        redundant = fc.find_redundant(loaded[factor_cols].dropna())
        # 可能有一些冗余（如不同周期的动量因子）

        # 6. 生成报告
        reporter = FactorAnalysisReporter()
        report_path = tmp_path / "report.html"
        reporter.generate_html(ic_results, [], redundant, report_path)
        assert report_path.exists()
        content = report_path.read_text(encoding="utf-8")
        assert "因子分析报告" in content

    def test_compute_and_factors_only(self, ohlcv_df: pd.DataFrame) -> None:
        """验证 compute_factors_only 不含 OHLCV 列。"""
        engine = FactorEngine(BUILTIN_FACTORS[:3])
        factors_only = engine.compute_factors_only(ohlcv_df)
        assert "close" not in factors_only.columns
        assert len(factors_only.columns) == 3

    def test_reload_and_recompute(self, ohlcv_df: pd.DataFrame, tmp_path: Path) -> None:
        """存储后重新加载，结果与重新计算一致。"""
        engine = FactorEngine(BUILTIN_FACTORS[:5])
        result1 = engine.compute(ohlcv_df)

        store = FactorStore(base_dir=tmp_path)
        store.save(result1, Symbol("600519"), "day")
        loaded = store.load(Symbol("600519"), "day")

        # 因子列值应一致
        for col in engine.factor_names:
            pd.testing.assert_series_equal(
                result1[col].reset_index(drop=True),
                loaded[col].reset_index(drop=True),
                check_names=False,
            )
