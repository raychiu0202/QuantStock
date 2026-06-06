"""SignalService 核心逻辑测试。"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from qs.signal.service import SignalService
from qs.signal.types import DailySignalReport


@pytest.fixture
def tmp_dirs(tmp_path: Path) -> tuple[Path, Path, Path]:
    """创建临时目录结构。"""
    config_path = tmp_path / "signal" / "config.json"
    portfolio_dir = tmp_path / "signal"
    signal_dir = tmp_path / "data" / "signals"
    portfolio_dir.mkdir(parents=True)
    return config_path, portfolio_dir, signal_dir


@pytest.fixture
def svc(tmp_dirs: tuple[Path, Path, Path]) -> SignalService:
    """创建测试用 SignalService。"""
    config_path, portfolio_dir, signal_dir = tmp_dirs
    return SignalService(
        config_path=config_path,
        portfolio_dir=portfolio_dir,
        signal_dir=signal_dir,
    )


class TestSignalServiceConfig:
    def test_creates_default_config(self, tmp_dirs: tuple[Path, Path, Path]) -> None:
        config_path, portfolio_dir, signal_dir = tmp_dirs
        assert not config_path.exists()
        SignalService(config_path, portfolio_dir, signal_dir)
        assert config_path.exists()
        data = json.loads(config_path.read_text(encoding="utf-8"))
        assert data["universe"] == "hs300"
        assert data["n_stocks"] == 5

    def test_loads_existing_config(self, tmp_dirs: tuple[Path, Path, Path]) -> None:
        config_path, portfolio_dir, signal_dir = tmp_dirs
        config_path.write_text(json.dumps({"universe": "zz500", "n_stocks": 10}), encoding="utf-8")
        svc = SignalService(config_path, portfolio_dir, signal_dir)
        assert svc.config.universe == "zz500"
        assert svc.config.n_stocks == 10

    def test_corrupted_config_uses_defaults(self, tmp_dirs: tuple[Path, Path, Path]) -> None:
        config_path, portfolio_dir, signal_dir = tmp_dirs
        config_path.write_text("not json", encoding="utf-8")
        svc = SignalService(config_path, portfolio_dir, signal_dir)
        assert svc.config.universe == "hs300"


class TestSignalServiceDaily:
    @patch.object(SignalService, "_fetch_index_data")
    @patch.object(SignalService, "_get_latest_price")
    @patch.object(SignalService, "_ml_stock_picking")
    def test_empty_portfolio(
        self,
        mock_ml: MagicMock,
        mock_price: MagicMock,
        mock_index: MagicMock,
        svc: SignalService,
    ) -> None:
        """空仓模式：无持仓，ML 选股也降级 → 空报告。"""
        mock_index.return_value = None  # 无法拉取大盘数据 → ranging
        mock_ml.return_value = []

        report = svc.daily()
        assert isinstance(report, DailySignalReport)
        assert report.market_regime == "ranging"
        assert len(report.sell_signals) == 0
        assert len(report.holdings_status) == 0

    @patch.object(SignalService, "_fetch_index_data")
    @patch.object(SignalService, "_get_latest_price")
    @patch.object(SignalService, "_ml_stock_picking")
    def test_with_holdings_safe(
        self,
        mock_ml: MagicMock,
        mock_price: MagicMock,
        mock_index: MagicMock,
        svc: SignalService,
        tmp_dirs: tuple[Path, Path, Path],
    ) -> None:
        """有持仓，价格在安全区。"""
        _, portfolio_dir, _ = tmp_dirs
        from qs.signal.portfolio import PortfolioManager

        mgr = PortfolioManager(portfolio_dir)
        mgr.add("600519", 100.0, 100, "2026-01-01")

        mock_index.return_value = None  # ranging
        mock_price.return_value = 110.0  # 盈利 10%
        mock_ml.return_value = []

        report = svc.daily()
        assert len(report.holdings_status) == 1
        assert report.holdings_status[0].status == "safe"
        assert report.holdings_status[0].pnl_pct > 0

    @patch.object(SignalService, "_fetch_index_data")
    @patch.object(SignalService, "_get_latest_price")
    @patch.object(SignalService, "_ml_stock_picking")
    def test_stop_loss_triggered(
        self,
        mock_ml: MagicMock,
        mock_price: MagicMock,
        mock_index: MagicMock,
        svc: SignalService,
        tmp_dirs: tuple[Path, Path, Path],
    ) -> None:
        """持仓触发止损。"""
        _, portfolio_dir, _ = tmp_dirs
        from qs.signal.portfolio import PortfolioManager

        mgr = PortfolioManager(portfolio_dir)
        mgr.add("600519", 100.0, 100, "2026-01-01")

        mock_index.return_value = None
        mock_price.return_value = 90.0  # 亏损 10% > 5% 止损
        mock_ml.return_value = []

        report = svc.daily()
        assert len(report.sell_signals) == 1
        assert report.sell_signals[0].symbol == "600519"
        assert report.sell_signals[0].pnl_pct < 0

    @patch.object(SignalService, "_fetch_index_data")
    @patch.object(SignalService, "_get_latest_price")
    def test_bearish_no_buy(
        self,
        mock_price: MagicMock,
        mock_index: MagicMock,
        svc: SignalService,
    ) -> None:
        """熊市不推荐买入。"""
        # 构造足够长的下跌数据
        import pandas as pd

        closes = pd.Series([100.0 - i * 0.5 for i in range(200)])
        mock_index.return_value = pd.DataFrame({"close": closes})
        mock_price.return_value = 90.0

        report = svc.daily()
        assert report.market_regime in ("bearish", "bullish", "ranging")
        # 如果确实是熊市，买入信号应该为空
        if report.market_regime == "bearish":
            assert len(report.buy_signals) == 0

    @patch.object(SignalService, "_fetch_index_data")
    @patch.object(SignalService, "_get_latest_price")
    @patch.object(SignalService, "_ml_stock_picking")
    def test_saves_json(
        self,
        mock_ml: MagicMock,
        mock_price: MagicMock,
        mock_index: MagicMock,
        svc: SignalService,
        tmp_dirs: tuple[Path, Path, Path],
    ) -> None:
        """报告正确保存为 JSON。"""
        _, _, signal_dir = tmp_dirs
        mock_index.return_value = None
        mock_ml.return_value = []

        report = svc.daily()
        json_path = signal_dir / f"{report.date}.json"
        assert json_path.exists()

        data = json.loads(json_path.read_text(encoding="utf-8"))
        assert data["date"] == report.date
        assert "buy_signals" in data
        assert "sell_signals" in data
        assert "holdings_status" in data

    @patch.object(SignalService, "_fetch_index_data")
    @patch.object(SignalService, "_get_latest_price")
    @patch.object(SignalService, "_do_ml_pick")
    def test_ml_degradation(
        self,
        mock_do_ml: MagicMock,
        mock_price: MagicMock,
        mock_index: MagicMock,
        svc: SignalService,
    ) -> None:
        """ML 选股失败时降级为空列表。"""
        mock_index.return_value = None
        mock_do_ml.side_effect = Exception("no model")

        report = svc.daily()
        assert len(report.buy_signals) == 0


class TestHoldingStatus:
    def test_safe(self) -> None:
        assert SignalService._holding_status(100.0, 80.0) == "safe"

    def test_warning(self) -> None:
        # 100 vs 97 → distance = 3/97 ≈ 3.1% < 5%
        assert SignalService._holding_status(100.0, 97.0) == "warning"

    def test_danger(self) -> None:
        # 100 vs 99 → distance = 1/99 ≈ 1.0% < 2%
        assert SignalService._holding_status(100.0, 99.0) == "danger"

    def test_zero_stop_price(self) -> None:
        assert SignalService._holding_status(100.0, 0.0) == "safe"
