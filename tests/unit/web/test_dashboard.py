"""Dashboard API 单元测试。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from qs.web.app import app
from qs.web.dashboard import _backtest_history


@pytest.fixture(autouse=True)
def _clear_history() -> None:
    """每个测试前清空回测历史。"""
    _backtest_history.clear()


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)


class TestDashboardStatus:
    def test_get_status(self, client: TestClient) -> None:
        """GET /api/dashboard/status 返回系统状态。"""
        resp = client.get("/api/dashboard/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "running"
        assert "timestamp" in data

    def test_get_positions(self, client: TestClient) -> None:
        """GET /api/dashboard/positions 返回持仓。"""
        resp = client.get("/api/dashboard/positions")
        assert resp.status_code == 200
        data = resp.json()
        assert "positions" in data
        assert "total_value" in data

    def test_get_recent_signals(self, client: TestClient) -> None:
        """GET /api/dashboard/signals/recent 返回信号。"""
        resp = client.get("/api/dashboard/signals/recent")
        assert resp.status_code == 200
        assert "signals" in resp.json()

    def test_get_risk_status(self, client: TestClient) -> None:
        """GET /api/dashboard/risk 返回风控状态。"""
        resp = client.get("/api/dashboard/risk")
        assert resp.status_code == 200
        data = resp.json()
        assert "heartbeat_ok" in data
        assert "daily_orders" in data


class TestBacktestHistory:
    def test_empty_history(self, client: TestClient) -> None:
        """初始历史为空。"""
        resp = client.get("/api/dashboard/history")
        assert resp.status_code == 200
        assert resp.json()["count"] == 0

    def test_save_and_list(self, client: TestClient) -> None:
        """保存后可列出。"""
        backtest = {"symbol": "600519", "strategy": "trend_breakout", "return": 12.5}
        resp = client.post("/api/dashboard/history", json=backtest)
        assert resp.status_code == 200
        assert resp.json()["id"] == 1

        resp = client.get("/api/dashboard/history")
        assert resp.json()["count"] == 1

    def test_get_detail(self, client: TestClient) -> None:
        """查看回测详情。"""
        backtest = {"symbol": "000858", "strategy": "combined"}
        client.post("/api/dashboard/history", json=backtest)

        resp = client.get("/api/dashboard/history/1")
        assert resp.status_code == 200
        data = resp.json()
        assert data["symbol"] == "000858"
        assert "saved_at" in data

    def test_get_detail_not_found(self, client: TestClient) -> None:
        """不存在的 ID 返回错误。"""
        resp = client.get("/api/dashboard/history/999")
        assert resp.status_code == 200
        assert "error" in resp.json()

    def test_compare(self, client: TestClient) -> None:
        """对比多次回测。"""
        client.post("/api/dashboard/history", json={"symbol": "600519"})
        client.post("/api/dashboard/history", json={"symbol": "000858"})

        resp = client.get("/api/dashboard/history/compare?ids=1,2")
        assert resp.status_code == 200
        assert resp.json()["count"] == 2

    def test_compare_partial(self, client: TestClient) -> None:
        """对比时部分 ID 存在。"""
        client.post("/api/dashboard/history", json={"symbol": "600519"})
        resp = client.get("/api/dashboard/history/compare?ids=1,999")
        assert resp.status_code == 200
        assert resp.json()["count"] == 1
