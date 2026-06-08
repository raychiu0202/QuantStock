"""FastAPI Web 应用单元测试。"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from qs.web.app import app
from qs.web.backtest_pages import (
    _build_chart_js,
    _build_form,
    _get_available_symbols,
    _metric_card,
)
from qs.web.compare_pages import _build_multi_chart_js


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)


class TestHelperFunctions:
    def test_metric_card_with_color(self) -> None:
        """_metric_card 生成带颜色的指标卡片。"""
        html = _metric_card("A", "评级", "#22c55e")
        assert "A" in html
        assert "评级" in html
        assert "#22c55e" in html

    def test_metric_card_without_color(self) -> None:
        """_metric_card 不传颜色时不添加 style。"""
        html = _metric_card("100", "交易次数")
        assert "100" in html
        assert "交易次数" in html
        assert "style=" not in html

    def test_build_form_basic(self) -> None:
        """_build_form 生成包含标的和策略选择器的表单。"""
        symbols = [{"symbol": "600519", "file": "/data/600519_day.parquet"}]
        html = _build_form(symbols)
        assert "<form" in html
        assert "600519" in html
        assert "bollinger_revert" in html

    def test_build_form_with_selected(self) -> None:
        """_build_form 选中指定标的。"""
        symbols = [{"symbol": "600519", "file": "/data/600519_day.parquet"}]
        html = _build_form(symbols, symbol="600519", strategy="trend_breakout")
        assert "selected" in html

    def test_build_chart_js_empty(self) -> None:
        """_build_chart_js 空数据生成 JS。"""
        js = _build_chart_js([])
        assert "const data" in js
        assert "<script>" in js

    def test_build_chart_js_with_data(self) -> None:
        """_build_chart_js 带数据生成 JS。"""
        data = [{"date": "2024-01-01", "equity": 100000}]
        js = _build_chart_js(data)
        assert "100000" in js

    def test_build_multi_chart_js(self) -> None:
        """_build_multi_chart_js 生成多曲线对比 JS。"""
        curves = {
            "trend_breakout": [{"date": "2024-01-01", "equity": 100000}],
        }
        colors = {"trend_breakout": "#f97316"}
        js = _build_multi_chart_js(curves, colors)
        assert "datasets" in js
        assert "#f97316" in js


class TestGetAvailableSymbols:
    @patch("qs.web.backtest_pages.StoragePath")
    def test_returns_symbols(self, mock_paths_cls: MagicMock) -> None:
        """获取可用标的列表。"""
        mock_path1 = MagicMock()
        mock_path1.name = "600519_day.parquet"
        mock_path1.__lt__ = lambda self, other: False
        mock_path2 = MagicMock()
        mock_path2.name = "000858_day.parquet"
        mock_path2.__lt__ = lambda self, other: True
        mock_paths_inst = MagicMock()
        mock_paths_inst.raw_dir.glob.return_value = [mock_path2, mock_path1]
        mock_paths_cls.return_value = mock_paths_inst

        symbols = _get_available_symbols()

        assert len(symbols) == 2
        assert {"symbol": "600519", "file": str(mock_path1)} in symbols
        assert {"symbol": "000858", "file": str(mock_path2)} in symbols

    @patch("qs.web.backtest_pages.StoragePath")
    def test_excludes_etf_510(self, mock_paths_cls: MagicMock) -> None:
        """排除 510 开头的 ETF。"""
        mock_path = MagicMock()
        mock_path.name = "510300_day.parquet"
        mock_paths_inst = MagicMock()
        mock_paths_inst.raw_dir.glob.return_value = [mock_path]
        mock_paths_cls.return_value = mock_paths_inst

        symbols = _get_available_symbols()
        assert len(symbols) == 0


class TestEndpoints:
    @patch("qs.web.backtest_pages._get_available_symbols", return_value=[])
    def test_index_page(self, mock_symbols: MagicMock, client: TestClient) -> None:
        """GET / 返回 HTML 主页。"""
        response = client.get("/")
        assert response.status_code == 200
        assert "QuantStock" in response.text

    @patch("qs.web.backtest_pages._get_available_symbols", return_value=[])
    def test_api_symbols(self, mock_symbols: MagicMock, client: TestClient) -> None:
        """GET /api/symbols 返回 JSON。"""
        response = client.get("/api/symbols")
        assert response.status_code == 200

    @patch("qs.web.backtest_pages._run_backtest")
    def test_api_backtest_error(self, mock_run: MagicMock, client: TestClient) -> None:
        """GET /api/backtest 返回错误信息。"""
        mock_run.return_value = {"error": "无数据: 000001"}
        response = client.get(
            "/api/backtest",
            params={"symbol": "000001", "start": "2024-01-01", "end": "2024-12-31"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "error" in data

    @patch("qs.web.backtest_pages._get_available_symbols", return_value=[])
    @patch("qs.web.backtest_pages._run_backtest")
    def test_backtest_page_error(
        self, mock_run: MagicMock, mock_symbols: MagicMock, client: TestClient
    ) -> None:
        """GET /backtest 错误时显示错误页面。"""
        mock_run.return_value = {"error": "无数据"}
        response = client.get(
            "/backtest",
            params={"symbol": "000001", "start": "2024-01-01", "end": "2024-12-31"},
        )
        assert response.status_code == 200
        assert "错误" in response.text

    @patch("qs.web.backtest_pages._get_available_symbols", return_value=[])
    @patch("qs.web.backtest_pages._run_backtest")
    def test_compare_page_no_data(
        self, mock_run: MagicMock, mock_symbols: MagicMock, client: TestClient
    ) -> None:
        """GET /compare 无数据时显示提示。"""
        mock_run.return_value = {"error": "无数据"}
        response = client.get(
            "/compare",
            params={"symbol": "000001"},
        )
        assert response.status_code == 200
