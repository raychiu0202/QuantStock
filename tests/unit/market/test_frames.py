"""load_adjusted_frame 测试 — 前复权与份额拆分/合并修正。"""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd
import pytest

from qs.market.frames import load_adjusted_frame


def _write(
    tmp_path: Path,
    closes: list[float],
    opens: list[float] | None = None,
    volume: list[float] | None = None,
    factors: list[float] | None = None,
) -> Path:
    n = len(closes)
    data: dict[str, object] = {
        "date": pd.date_range("2024-01-02", periods=n, freq="B"),
        "open": opens or closes,
        "high": [c * 1.01 for c in closes],
        "low": [c * 0.99 for c in closes],
        "close": closes,
        "volume": volume or [1_000_000.0] * n,
    }
    if factors is not None:
        data["adjust_factor"] = factors
    path = tmp_path / "test_day.parquet"
    pd.DataFrame(data).to_parquet(path)
    return path


def test_split_gap_repaired(tmp_path: Path) -> None:
    # 第 4 天 1 拆 2：10.2 → 5.05
    path = _write(
        tmp_path,
        closes=[10.0, 10.1, 10.2, 5.05, 5.10],
        opens=[10.0, 10.1, 10.2, 5.05, 5.10],
        volume=[1_000_000.0] * 5,
    )
    df = load_adjusted_frame(path)

    assert df["close"].iloc[2] == pytest.approx(5.05)
    assert df["close"].iloc[1] == pytest.approx(10.1 * 5.05 / 10.2)
    # 前 3 天成交量按拆股比例放大（10.2 → 5.05）
    assert df["volume"].iloc[0] == pytest.approx(1_000_000.0 * 10.2 / 5.05)
    # 修正后没有 >30% 的假跳空
    ret = df["open"] / df["close"].shift(1)
    assert (ret.dropna() > 0.7).all()


def test_reverse_split_gap_repaired(tmp_path: Path) -> None:
    # 第 3 天份额合并：4.0 → 10.0
    path = _write(
        tmp_path,
        closes=[4.0, 4.1, 10.0, 10.2],
        opens=[4.0, 4.1, 10.0, 10.2],
        volume=[1_000_000.0] * 4,
    )
    df = load_adjusted_frame(path)

    assert df["close"].iloc[1] == pytest.approx(10.0)
    assert df["close"].iloc[0] == pytest.approx(4.0 / 4.1 * 10.0)
    assert df["volume"].iloc[1] == pytest.approx(1_000_000.0 * 4.1 / 10.0)


def test_normal_moves_untouched(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        closes=[10.0, 10.2, 9.9, 10.1],
        opens=[10.0, 10.2, 9.9, 10.1],
        volume=[1_000_000.0] * 4,
    )
    df = load_adjusted_frame(path)
    assert df["close"].tolist() == [10.0, 10.2, 9.9, 10.1]
    assert df["volume"].tolist() == [1_000_000.0] * 4


def test_adjust_factor_already_smooths_split(tmp_path: Path) -> None:
    # 复权因子已把拆分折算进历史价，不应再次修正
    path = _write(
        tmp_path,
        closes=[10.0, 10.0, 3.33, 3.35],
        opens=[10.0, 10.0, 3.33, 3.35],
        volume=[1_000_000.0] * 4,
        factors=[1 / 3, 1 / 3, 1.0, 1.0],
    )
    df = load_adjusted_frame(path)

    assert math.isclose(float(df["close"].iloc[0]), 10.0 / 3.0, rel_tol=1e-6)
    assert df["volume"].tolist() == [1_000_000.0] * 4


def test_drops_zero_volume_rows(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        closes=[10.0, 10.1, 10.2],
        volume=[1_000_000.0, 0.0, 1_100_000.0],
    )
    df = load_adjusted_frame(path)
    assert len(df) == 2
    assert df["close"].tolist() == [10.0, 10.2]
