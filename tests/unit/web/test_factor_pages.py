"""因子分析 Web 页面测试。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from qs.web.app import app

client = TestClient(app)


class TestFactorPages:
    def test_factor_page(self) -> None:
        resp = client.get("/factor")
        assert resp.status_code == 200
        assert "因子分析" in resp.text

    def test_factor_page_with_symbol(self) -> None:
        resp = client.get("/factor", params={"symbol": "nonexistent"})
        assert resp.status_code == 200
        # 不存在的标的应显示错误信息
        assert "因子数据不存在" in resp.text

    def test_factor_detail_missing(self) -> None:
        resp = client.get("/factor/detail", params={"symbol": "nonexistent", "name": "test"})
        assert resp.status_code == 200

    def test_api_factor_analysis_missing(self) -> None:
        resp = client.get("/api/factor/analysis", params={"symbol": "nonexistent"})
        assert resp.status_code == 200
        data = resp.json()
        assert "error" in data

    def test_factor_page_has_nav(self) -> None:
        resp = client.get("/factor")
        assert "因子" in resp.text
        assert "ML选股" in resp.text
