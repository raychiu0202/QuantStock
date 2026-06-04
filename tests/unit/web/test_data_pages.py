"""数据管理页面测试。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from qs.web.app import app

client = TestClient(app)


class TestDataPage:
    def test_data_page_returns_html(self) -> None:
        resp = client.get("/data")
        assert resp.status_code == 200
        html = resp.text
        assert "数据管理" in html
        assert "原始数据" in html
        assert "因子数据" in html
        assert "qs" in html

    def test_data_page_has_nav(self) -> None:
        resp = client.get("/data")
        html = resp.text
        assert "首页" in html
        assert "因子" in html
        assert "ML选股" in html
        assert "数据管理" in html

    def test_data_page_has_metrics(self) -> None:
        resp = client.get("/data")
        html = resp.text
        assert "原始数据标的" in html
        assert "因子数据标的" in html
        assert "总存储" in html
