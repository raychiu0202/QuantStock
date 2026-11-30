"""SignalService 每日信号测试。"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from qs.signal.portfolio import PortfolioManager
from qs.signal.service import SignalService, normalize_symbol
from qs.signal.types import DailySignalReport, Holding

_ROWS = 140
_START = "2023-01-02"


@pytest.fixture(autouse=True)
def _stub_names(monkeypatch: pytest.MonkeyPatch) -> None:
    """单元测试不访问网络获取中文名。"""
    monkeypatch.setattr("qs.signal.service.get_name", lambda symbol: "")


def _frame(closes: list[float], volume: list[float]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": pd.date_range(_START, periods=_ROWS, freq="B"),
            "open": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "close": closes,
            "volume": volume,
            "adjust_factor": [1.0] * _ROWS,
        }
    )


def _breakout_frame() -> pd.DataFrame:
    """缓涨后最后一根放量突破。"""
    closes: list[float] = []
    price = 10.0
    for i in range(_ROWS):
        price *= 1.06 if i == _ROWS - 1 else 1.003
        closes.append(price)
    volume = [1_000_000.0] * _ROWS
    volume[-1] = 3_000_000.0
    return _frame(closes, volume)


def _falling_frame() -> pd.DataFrame:
    """持续下跌，用于触发持仓清仓。"""
    closes: list[float] = []
    price = 30.0
    for _ in range(_ROWS):
        price *= 0.99
        closes.append(price)
    return _frame(closes, [1_000_000.0] * _ROWS)


def _index_frame(rising: bool = True) -> pd.DataFrame:
    factor = 1.002 if rising else 0.995
    closes = [3000.0 * (factor**i) for i in range(_ROWS)]
    return _frame(closes, [1e8] * _ROWS)


def _setup(
    tmp_path: Path,
    frames: dict[str, pd.DataFrame],
    max_positions: int = 5,
    rising_index: bool = True,
    index_symbol: str = "IDX",
) -> tuple[SignalService, Path]:
    data_dir = tmp_path / "raw"
    data_dir.mkdir()
    _index_frame(rising_index).to_parquet(data_dir / f"{index_symbol}_day.parquet")
    for sym, frame in frames.items():
        frame.to_parquet(data_dir / f"{sym}_day.parquet")

    config_dir = tmp_path / "signal"
    config_dir.mkdir()
    config_path = config_dir / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "symbols": list(frames),
                "capital": 100_000.0,
                "risk_per_trade": 0.005,
                "max_positions": max_positions,
                "index_symbol": index_symbol,
                "data_dir": str(data_dir),
            }
        ),
        encoding="utf-8",
    )
    svc = SignalService(
        config_path=config_path,
        portfolio_dir=config_dir,
        signal_dir=tmp_path / "signals",
        data_dir=data_dir,
    )
    return svc, config_dir


class TestConfig:
    def test_creates_default_config(self, tmp_path: Path) -> None:
        config_path = tmp_path / "signal" / "config.json"
        SignalService(config_path=config_path)
        data = json.loads(config_path.read_text(encoding="utf-8"))
        assert data["capital"] == 100_000.0
        assert len(data["symbols"]) == 12

    def test_loads_existing_config(self, tmp_path: Path) -> None:
        config_path = tmp_path / "signal" / "config.json"
        config_path.parent.mkdir(parents=True)
        config_path.write_text(json.dumps({"capital": 50000, "max_positions": 3}), encoding="utf-8")
        svc = SignalService(config_path=config_path)
        assert svc.config.capital == 50_000.0
        assert svc.config.max_positions == 3


class TestDaily:
    def test_breakout_generates_entry(self, tmp_path: Path) -> None:
        svc, _ = _setup(tmp_path, {"AAA": _breakout_frame()})
        report = svc.daily()

        assert isinstance(report, DailySignalReport)
        assert report.market_regime == "bullish"
        assert len(report.actions) == 1
        action = report.actions[0]
        assert action.symbol == "AAA"
        assert action.state == "空仓"
        assert action.action == "entry"
        assert action.quantity >= 100
        assert action.quantity % 100 == 0
        assert action.stop_price < action.price

    def test_bearish_blocks_entry(self, tmp_path: Path) -> None:
        svc, _ = _setup(tmp_path, {"AAA": _breakout_frame()}, rising_index=False)
        report = svc.daily()

        assert report.market_regime == "bearish"
        assert report.actions[0].action == "none"
        assert "熊市" in report.actions[0].reason

    def test_holding_stop_triggers_exit(self, tmp_path: Path) -> None:
        svc, config_dir = _setup(tmp_path, {"AAA": _falling_frame()})
        PortfolioManager(config_dir).save(
            [
                Holding(
                    symbol="AAA",
                    entry_price=10.0,
                    quantity=1000,
                    entry_date="2023-02-01",
                    initial_quantity=1000,
                    initial_stop_distance=1.0,
                    stop_price=9.0,
                    avg_cost=10.0,
                    highest_high=10.5,
                )
            ]
        )

        report = svc.daily()
        action = report.actions[0]
        assert action.state == "持有"
        assert action.action == "exit"
        assert action.quantity == 1000

        saved = PortfolioManager(config_dir).load()[0]
        assert saved.quantity == 1000
        assert saved.stop_price == 9.0

    def test_max_positions_limits_entries(self, tmp_path: Path) -> None:
        svc, _ = _setup(
            tmp_path,
            {"AAA": _breakout_frame(), "BBB": _breakout_frame()},
            max_positions=1,
        )
        report = svc.daily()

        entries = [a for a in report.actions if a.action == "entry"]
        assert len(entries) == 1
        blocked = [a for a in report.actions if a.action == "none"]
        assert any("满仓" in a.reason for a in blocked)

    def test_index_symbol_not_traded(self, tmp_path: Path) -> None:
        svc, _ = _setup(tmp_path, {"AAA": _breakout_frame()})
        report = svc.daily()
        assert all(a.symbol != "IDX" for a in report.actions)

    def test_saves_json_report(self, tmp_path: Path) -> None:
        svc, _ = _setup(tmp_path, {"AAA": _breakout_frame()})
        report = svc.daily()

        path = tmp_path / "signals" / f"{report.date}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["market_regime"] == "bullish"
        assert data["position_cap"] == pytest.approx(0.8)
        assert data["actions"][0]["symbol"] == "AAA"
        assert data["actions"][0]["action"] == "entry"

    def test_missing_data_raises(self, tmp_path: Path) -> None:
        svc, _ = _setup(tmp_path, {"AAA": _breakout_frame()})
        (tmp_path / "raw" / "AAA_day.parquet").unlink()
        with pytest.raises(FileNotFoundError, match="缺少数据"):
            svc.daily()

    def test_report_includes_potential(self, tmp_path: Path) -> None:
        svc, _ = _setup(tmp_path, {"AAA": _breakout_frame()})
        report = svc.daily()
        action = report.actions[0]
        assert 0.0 <= action.potential <= 100.0
        data = json.loads((tmp_path / "signals" / f"{report.date}.json").read_text())
        assert "potential" in data["actions"][0]


class TestSymbolPool:
    def test_normalize_symbol(self) -> None:
        assert normalize_symbol("sh600519") == "600519"
        assert normalize_symbol("SZ000001") == "000001"
        assert normalize_symbol("518880") == "518880"
        assert normalize_symbol("1") == "000001"

    def test_normalize_invalid(self) -> None:
        with pytest.raises(ValueError):
            normalize_symbol("abcdef")
        with pytest.raises(ValueError):
            normalize_symbol("1234567")

    def test_add_existing_data(self, tmp_path: Path) -> None:
        svc, config_dir = _setup(tmp_path, {"600519": _breakout_frame()})
        _breakout_frame().to_parquet(tmp_path / "raw" / "000001_day.parquet")
        sym = svc.add_symbol("sz000001")

        assert sym == "000001"
        assert "000001" in svc.config.symbols
        config = json.loads((config_dir / "config.json").read_text(encoding="utf-8"))
        assert "000001" in config["symbols"]

    def test_add_duplicate_rejected(self, tmp_path: Path) -> None:
        svc, _ = _setup(tmp_path, {"600519": _breakout_frame()})
        with pytest.raises(ValueError, match="已在标的池"):
            svc.add_symbol("600519")

    def test_add_index_rejected(self, tmp_path: Path) -> None:
        svc, _ = _setup(tmp_path, {"600519": _breakout_frame()}, index_symbol="510300")
        with pytest.raises(ValueError, match="大盘基准"):
            svc.add_symbol("510300")

    def test_add_downloads_missing_data(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        svc, _ = _setup(tmp_path, {"600519": _breakout_frame()})
        frame = _breakout_frame()
        data_dir = tmp_path / "raw"

        def fake_ensure(self: SignalService, sym: str) -> None:
            frame.to_parquet(data_dir / f"{sym}_day.parquet")

        monkeypatch.setattr(SignalService, "_ensure_data", fake_ensure)
        assert svc.add_symbol("000001") == "000001"
        assert "000001" in svc.config.symbols

    def test_remove_symbol(self, tmp_path: Path) -> None:
        svc, config_dir = _setup(
            tmp_path, {"600519": _breakout_frame(), "000001": _breakout_frame()}
        )
        assert svc.remove_symbol("000001") == "000001"
        assert "000001" not in svc.config.symbols
        config = json.loads((config_dir / "config.json").read_text(encoding="utf-8"))
        assert "000001" not in config["symbols"]

    def test_remove_unknown_rejected(self, tmp_path: Path) -> None:
        svc, _ = _setup(tmp_path, {"600519": _breakout_frame()})
        with pytest.raises(ValueError, match="不在标的池"):
            svc.remove_symbol("000001")

    def test_remove_with_holding_rejected(self, tmp_path: Path) -> None:
        svc, config_dir = _setup(
            tmp_path, {"600519": _breakout_frame(), "000001": _breakout_frame()}
        )
        PortfolioManager(config_dir).save(
            [Holding(symbol="000001", entry_price=10.0, quantity=100, entry_date="2023-02-01")]
        )
        with pytest.raises(ValueError, match="还有持仓"):
            svc.remove_symbol("000001")

    def test_remove_last_rejected(self, tmp_path: Path) -> None:
        svc, _ = _setup(tmp_path, {"600519": _breakout_frame()})
        with pytest.raises(ValueError, match="至少需要保留"):
            svc.remove_symbol("600519")
