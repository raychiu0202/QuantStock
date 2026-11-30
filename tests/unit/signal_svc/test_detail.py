"""标的详情分析测试 — 因子、规则、量价解读、数据装配。"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from qs.signal.detail import analyze_frame, build_symbol_detail
from qs.strategy.builtin.trend_follow import TrendAnalyzer, TrendPosition

_ROWS = 140


def _frame(rows: int = _ROWS) -> pd.DataFrame:
    """缓涨后最后一根放量突破的合成日线。"""
    closes: list[float] = []
    price = 10.0
    for i in range(rows):
        price *= 1.06 if i == rows - 1 else 1.003
        closes.append(price)
    volume = [1_000_000.0] * rows
    volume[-1] = 3_000_000.0
    return pd.DataFrame(
        {
            "date": pd.date_range("2023-01-02", periods=rows, freq="B"),
            "open": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "close": closes,
            "volume": volume,
            "adjust_factor": [1.0] * rows,
        }
    )


def _prepared() -> pd.DataFrame:
    return TrendAnalyzer().prepare(_frame())


class TestAnalyzeFrame:
    def test_empty_position_checks_entry_rules(self) -> None:
        df = _prepared()
        analysis = analyze_frame(df, len(df) - 1, None, "bullish")

        assert analysis.decision.action == "entry"
        assert len(analysis.conditions) == 7
        assert all(c.passed for c in analysis.conditions)
        labels = [label for label, _ in analysis.factors]
        assert "RSI14" in labels
        assert "60 日位置" in labels
        assert "20 日平均成交额" in labels
        assert len(analysis.factors) == 13
        assert any("放量" in s for s in analysis.volume_analysis)
        assert any("OBV" in s for s in analysis.volume_analysis)

    def test_bearish_reports_no_entry(self) -> None:
        df = _prepared()
        analysis = analyze_frame(df, len(df) - 1, None, "bearish")

        assert analysis.decision.action == "none"
        assert "熊市" in analysis.decision.reason
        assert not analysis.conditions[0].passed

    def test_holding_checks_sell_and_add_rules(self) -> None:
        df = _prepared()
        close = float(df["close"].iloc[-1])
        position = TrendPosition(
            entry_price=close * 0.7,
            entry_date="2023-03-01",
            quantity=1000,
            initial_quantity=1000,
            initial_stop_distance=0.1,
            stop_price=close * 0.6,
            avg_cost=close * 0.7,
            highest_high=close,
        )

        analysis = analyze_frame(df, len(df) - 1, position, "bullish")

        assert len(analysis.conditions) == 5
        assert all(c.passed for c in analysis.conditions)
        assert analysis.decision.action == "add"

    def test_invalid_index_raises(self) -> None:
        df = _prepared()
        with pytest.raises(IndexError):
            analyze_frame(df, len(df), None, "bullish")


class TestBuildSymbolDetail:
    def _setup(self, tmp_path: Path) -> tuple[Path, Path, Path]:
        data_dir = tmp_path / "raw"
        data_dir.mkdir()
        _frame().to_parquet(data_dir / "AAA_day.parquet")
        _frame().to_parquet(data_dir / "IDX_day.parquet")

        signal_dir = tmp_path / "signal"
        signal_dir.mkdir()
        config_path = signal_dir / "config.json"
        config_path.write_text(
            json.dumps(
                {
                    "symbols": ["AAA"],
                    "index_symbol": "IDX",
                    "data_dir": str(data_dir),
                }
            ),
            encoding="utf-8",
        )
        return config_path, signal_dir, data_dir

    def test_builds_detail_from_local_data(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr("qs.signal.detail.get_name", lambda symbol: "测试标的")
        config_path, signal_dir, data_dir = self._setup(tmp_path)

        detail = build_symbol_detail(
            "AAA",
            config_path=config_path,
            portfolio_dir=signal_dir,
            data_dir=data_dir,
        )

        assert detail.symbol == "AAA"
        assert detail.name == "测试标的"
        assert detail.action == "entry"
        assert detail.quantity >= 100
        assert not detail.bars.empty
        # 保留完整历史，K 线图按周期与区间截取
        assert len(detail.bars) >= 120
        assert detail.data_date

    def test_unknown_symbol_raises(self, tmp_path: Path) -> None:
        config_path, signal_dir, data_dir = self._setup(tmp_path)
        with pytest.raises(KeyError):
            build_symbol_detail(
                "ZZZ",
                config_path=config_path,
                portfolio_dir=signal_dir,
                data_dir=data_dir,
            )
