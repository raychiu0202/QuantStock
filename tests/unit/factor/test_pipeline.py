"""FactorPipeline 多股因子管道测试。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from qs.commons.types import Symbol
from qs.factor.pipeline import FactorPipeline
from qs.factor.store import FactorStore


def _make_factor_df(n: int = 100, seed: int = 42) -> pd.DataFrame:
    """构造含因子的合成 DataFrame。"""
    np.random.seed(seed)
    dates = pd.date_range("2024-01-01", periods=n, freq="B")
    close = 10.0 + np.cumsum(np.random.randn(n) * 0.1)
    return pd.DataFrame(
        {
            "date": dates,
            "open": close - 0.1,
            "high": close + 0.2,
            "low": close - 0.2,
            "close": close,
            "volume": np.random.randint(1000, 10000, n).astype(float),
            "amount": np.random.randint(10000, 100000, n).astype(float),
            "momentum_20d": np.random.randn(n),
            "volatility_20d": np.abs(np.random.randn(n)),
            "rsi_14": np.random.uniform(20, 80, n),
        }
    )


@pytest.fixture()
def factor_store_with_data(tmp_path: Path) -> tuple[FactorStore, list[str]]:
    """创建包含多只股票因子数据的 FactorStore。"""
    store = FactorStore(tmp_path)
    symbols = ["600519", "000858", "601318"]

    for i, sym in enumerate(symbols):
        df = _make_factor_df(seed=42 + i)
        store.save(df, Symbol(sym), "day")

    return store, symbols


class TestFactorPipeline:
    def test_load_panel(
        self,
        factor_store_with_data: tuple[FactorStore, list[str]],
    ) -> None:
        store, symbols = factor_store_with_data
        pipeline = FactorPipeline(store)
        panel = pipeline.load_panel(symbols, "day")

        assert panel.n_symbols == 3
        assert panel.n_rows > 0
        assert len(panel.factor_names) == 3
        assert "momentum_20d" in panel.factor_names

    def test_load_panel_missing_symbol(
        self,
        factor_store_with_data: tuple[FactorStore, list[str]],
    ) -> None:
        store, symbols = factor_store_with_data
        pipeline = FactorPipeline(store)
        # 加入一个不存在的标的
        all_syms = symbols + ["999999"]
        panel = pipeline.load_panel(all_syms, "day")

        assert panel.n_symbols == 3  # 999999 被跳过

    def test_load_panel_empty(self, tmp_path: Path) -> None:
        store = FactorStore(tmp_path)
        pipeline = FactorPipeline(store)
        panel = pipeline.load_panel(["999999", "888888"], "day")

        assert panel.n_rows == 0
        assert panel.n_symbols == 0

    def test_load_panel_forward_return(
        self,
        factor_store_with_data: tuple[FactorStore, list[str]],
    ) -> None:
        store, symbols = factor_store_with_data
        pipeline = FactorPipeline(store)
        panel = pipeline.load_panel(symbols, "day", forward_period=5)

        assert "forward_return" in panel.df.columns
        # 最后 5 行每只股票应为 NaN（被 dropna 去掉）
        assert panel.df["forward_return"].notna().all()

    def test_load_panel_specific_factors(
        self,
        factor_store_with_data: tuple[FactorStore, list[str]],
    ) -> None:
        store, symbols = factor_store_with_data
        pipeline = FactorPipeline(store)
        panel = pipeline.load_panel(symbols, "day", factor_columns=["momentum_20d"])

        assert "momentum_20d" in panel.df.columns
        assert "rsi_14" not in panel.df.columns

    def test_panel_data_properties(
        self,
        factor_store_with_data: tuple[FactorStore, list[str]],
    ) -> None:
        store, symbols = factor_store_with_data
        pipeline = FactorPipeline(store)
        panel = pipeline.load_panel(symbols, "day")

        assert panel.n_dates > 0
        assert panel.n_rows > 0
