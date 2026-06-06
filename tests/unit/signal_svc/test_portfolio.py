"""PortfolioManager 测试。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from qs.signal.portfolio import PortfolioManager


@pytest.fixture
def portfolio_dir(tmp_path: Path) -> Path:
    """临时持仓目录。"""
    d = tmp_path / "signal"
    d.mkdir()
    return d


class TestPortfolioManager:
    def test_load_empty(self, portfolio_dir: Path) -> None:
        mgr = PortfolioManager(portfolio_dir)
        assert mgr.load() == []

    def test_load_nonexistent(self, tmp_path: Path) -> None:
        mgr = PortfolioManager(tmp_path / "nonexistent")
        assert mgr.load() == []

    def test_load_corrupted_json(self, portfolio_dir: Path) -> None:
        path = portfolio_dir / "portfolio.json"
        path.write_text("not json", encoding="utf-8")
        mgr = PortfolioManager(portfolio_dir)
        assert mgr.load() == []

    def test_load_empty_file(self, portfolio_dir: Path) -> None:
        path = portfolio_dir / "portfolio.json"
        path.write_text("", encoding="utf-8")
        mgr = PortfolioManager(portfolio_dir)
        assert mgr.load() == []

    def test_add_and_load(self, portfolio_dir: Path) -> None:
        mgr = PortfolioManager(portfolio_dir)
        mgr.add("600519", 1800.0, 100, "2026-01-15")
        holdings = mgr.load()
        assert len(holdings) == 1
        assert holdings[0].symbol == "600519"
        assert holdings[0].entry_price == 1800.0
        assert holdings[0].quantity == 100

    def test_add_multiple(self, portfolio_dir: Path) -> None:
        mgr = PortfolioManager(portfolio_dir)
        mgr.add("600519", 1800.0, 100, "2026-01-15")
        mgr.add("000858", 128.5, 300, "2026-02-01")
        holdings = mgr.load()
        assert len(holdings) == 2

    def test_add_updates_existing(self, portfolio_dir: Path) -> None:
        mgr = PortfolioManager(portfolio_dir)
        mgr.add("600519", 1800.0, 100, "2026-01-15")
        mgr.add("600519", 1850.0, 200, "2026-03-01")
        holdings = mgr.load()
        assert len(holdings) == 1
        assert holdings[0].entry_price == 1850.0
        assert holdings[0].quantity == 200

    def test_remove(self, portfolio_dir: Path) -> None:
        mgr = PortfolioManager(portfolio_dir)
        mgr.add("600519", 1800.0, 100, "2026-01-15")
        mgr.add("000858", 128.5, 300, "2026-02-01")
        assert mgr.remove("600519") is True
        holdings = mgr.load()
        assert len(holdings) == 1
        assert holdings[0].symbol == "000858"

    def test_remove_nonexistent(self, portfolio_dir: Path) -> None:
        mgr = PortfolioManager(portfolio_dir)
        assert mgr.remove("999999") is False

    def test_json_format(self, portfolio_dir: Path) -> None:
        mgr = PortfolioManager(portfolio_dir)
        mgr.add("600519", 1800.0, 100, "2026-01-15")
        path = portfolio_dir / "portfolio.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(data, list)
        assert data[0]["symbol"] == "600519"

    def test_creates_directory(self, tmp_path: Path) -> None:
        nested = tmp_path / "deep" / "dir"
        mgr = PortfolioManager(nested)
        mgr.add("600519", 1800.0, 100, "2026-01-15")
        assert (nested / "portfolio.json").exists()
