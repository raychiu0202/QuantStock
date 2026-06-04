"""多股因子管道——批量加载 + 合并为 Panel。

FactorPipeline 从 FactorStore 加载多只股票的因子数据，
合并为一个 Panel DataFrame（columns: 因子名 + forward_return,
index: 多行，每行 = 日期 + 股票）。

依赖约束：仅依赖 qs.factor + qs.storage + qs.commons + pandas/numpy。
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from qs.commons.types import Symbol
from qs.factor.store import FactorStore

__all__ = ["FactorPipeline", "PanelData"]


@dataclass(frozen=True)
class PanelData:
    """多股截面面板数据。

    Attributes:
        df: 合并后的 DataFrame，含 symbol + date + 因子列 + forward_return。
        factor_names: 因子列名列表。
        symbols: 包含的标的列表。
        n_dates: 日期数。
        n_symbols: 标的数。
    """

    df: pd.DataFrame
    factor_names: list[str]
    symbols: list[str]

    @property
    def n_dates(self) -> int:
        if "date" not in self.df.columns:
            return 0
        return self.df["date"].nunique()

    @property
    def n_symbols(self) -> int:
        return len(self.symbols)

    @property
    def n_rows(self) -> int:
        return len(self.df)


class FactorPipeline:
    """多股因子批量加载管道。

    Args:
        store: FactorStore 实例。
    """

    def __init__(self, store: FactorStore) -> None:
        self._store = store

    @property
    def store(self) -> FactorStore:
        return self._store

    def load_panel(
        self,
        symbols: list[str] | list[Symbol],
        timeframe: str,
        forward_period: int = 20,
        factor_columns: list[str] | None = None,
        include_close: bool = False,
    ) -> PanelData:
        """加载多股因子数据并合并为面板。

        Args:
            symbols: 标的列表。
            timeframe: K 线周期。
            forward_period: 前瞻收益率窗口（默认 20）。
            factor_columns: 指定因子列（None 则自动检测）。
            include_close: 是否包含收盘价列（回测交易需要）。

        Returns:
            PanelData 包含合并后的面板。
        """
        sym_list = [str(s) for s in symbols]
        frames: list[pd.DataFrame] = []
        detected_factors: list[str] = []

        ohlcv_cols = {
            "date",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "amount",
            "adjust_factor",
        }

        for sym in sym_list:
            sym_obj = Symbol(sym)
            if not self._store.exists(sym_obj, timeframe):
                continue

            df = self._store.load(sym_obj, timeframe)
            df["symbol"] = sym

            # 检测因子列
            if not detected_factors:
                detected_factors = [c for c in df.columns if c not in ohlcv_cols and c != "symbol"]

            # 计算前瞻收益率
            if "close" in df.columns:
                df["forward_return"] = df["close"].pct_change(forward_period).shift(-forward_period)

            # 选择需要的列
            cols_to_keep = ["symbol", "date"]
            if include_close and "close" in df.columns:
                cols_to_keep.append("close")
            if factor_columns:
                cols_to_keep += [c for c in factor_columns if c in df.columns]
            else:
                cols_to_keep += detected_factors

            if "forward_return" in df.columns:
                cols_to_keep.append("forward_return")

            available = [c for c in cols_to_keep if c in df.columns]
            df = df[available].copy()
            frames.append(df)

        if not frames:
            return PanelData(
                df=pd.DataFrame(),
                factor_names=[],
                symbols=[],
            )

        merged = pd.concat(frames, ignore_index=True)

        # 去掉 forward_return 为 NaN 的行
        if "forward_return" in merged.columns:
            merged = merged.dropna(subset=["forward_return"])

        actual_factors = factor_columns or detected_factors

        return PanelData(
            df=merged,
            factor_names=actual_factors,
            symbols=[s for s in sym_list if s in merged["symbol"].unique()],
        )
