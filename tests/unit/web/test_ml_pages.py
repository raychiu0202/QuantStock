"""ML 选股 Web 页面测试。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from qs.web.app import app

client = TestClient(app)


class TestMLPages:
    def test_ml_page(self) -> None:
        resp = client.get("/ml")
        assert resp.status_code == 200
        assert "ML 选股" in resp.text

    def test_ml_page_has_models_section(self) -> None:
        resp = client.get("/ml")
        assert "已保存模型" in resp.text

    def test_ml_train_form_missing(self) -> None:
        resp = client.get("/ml/train-form", params={"symbol": "nonexistent"})
        assert resp.status_code == 200
        assert "因子数据不存在" in resp.text

    def test_ml_score_missing_model(self) -> None:
        resp = client.get("/ml/score", params={"model": "nonexistent"})
        assert resp.status_code == 200
        assert "模型不存在" in resp.text

    def test_api_models(self) -> None:
        resp = client.get("/api/ml/models")
        assert resp.status_code == 200
        data = resp.json()
        assert "models" in data

    def test_ml_page_has_nav(self) -> None:
        resp = client.get("/ml")
        assert "因子" in resp.text
        assert "ML选股" in resp.text
