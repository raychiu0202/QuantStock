"""趋势交易页面测试 — 动作表、K 线、详情页、路由。"""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from qs.signal.detail import Condition, SymbolDetail
from qs.strategy.builtin.trend_follow import TrendAnalyzer
from qs.web.app import app
from qs.web.kline import render_kline_svg
from qs.web.signal_pages import (
    _build_detail_error,
    _build_detail_page,
    _render_action_table,
)


def _bars() -> pd.DataFrame:
    rows = 80
    closes = [10.0 + i * 0.05 for i in range(rows)]
    raw = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-02", periods=rows, freq="B"),
            "open": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "close": closes,
            "volume": [1_000_000.0 + i * 10_000 for i in range(rows)],
        }
    )
    return TrendAnalyzer().prepare(raw)


def _detail() -> SymbolDetail:
    bars = _bars()
    return SymbolDetail(
        symbol="518880",
        name="黄金ETF华安",
        data_date="2026-11-30",
        regime="bullish",
        holding=None,
        action="entry",
        quantity=1000,
        price=13.95,
        stop_price=12.9,
        reason="右侧突破：收盘 13.95 > 前20日高点 13.8，量比 1.8",
        bars=bars,
        factors=[("收盘价", "13.95"), ("RSI14", "61.2")],
        conditions=[Condition("收盘 > MA20", True, "13.95 / 13.2", "收盘在 MA20 上方")],
        volume_analysis=["量比 1.80：今天成交是近 20 日均量的 1.80 倍，属于放量。"],
    )


class TestActionTable:
    def test_renders_name_and_detail_link(self) -> None:
        actions: list[dict[str, object]] = [
            {
                "symbol": "518880",
                "name": "黄金ETF华安",
                "state": "空仓",
                "action": "entry",
                "quantity": 1000,
                "price": 13.95,
                "stop_price": 12.9,
                "reason": "放量突破",
            }
        ]
        html = _render_action_table(actions, {})
        assert "黄金ETF华安" in html
        assert "/signal/detail/518880" in html
        assert "详情" in html
        assert "建仓买入" in html

    def test_falls_back_to_name_map(self) -> None:
        actions: list[dict[str, object]] = [
            {"symbol": "518880", "action": "none", "reason": "等待"}
        ]
        html = _render_action_table(actions, {"518880": "黄金ETF华安"})
        assert "黄金ETF华安" in html


class TestKline:
    def test_renders_svg(self) -> None:
        svg = render_kline_svg(_bars().tail(60))
        assert "<svg" in svg
        assert "MA20" in svg
        assert "MA60" in svg
        assert "<rect" in svg
        assert "polyline" in svg

    def test_empty_frame(self) -> None:
        html = render_kline_svg(pd.DataFrame())
        assert "暂无行情数据" in html


class TestDetailPage:
    def test_contains_analysis_sections(self) -> None:
        html = _build_detail_page(_detail())
        assert "黄金ETF华安" in html
        assert "当前建议" in html
        assert "K 线图" in html
        assert "量价分析" in html
        assert "常用因子" in html
        assert "规则检查" in html
        assert "建仓买入" in html
        assert "✓ 通过" in html

    def test_error_page(self) -> None:
        html = _build_detail_error("标的 AAA 不在交易池中")
        assert "无法打开详情" in html
        assert "标的 AAA 不在交易池中" in html

    def test_route(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("qs.web.signal_pages.build_symbol_detail", lambda symbol: _detail())
        client = TestClient(app)
        response = client.get("/signal/detail/518880")
        assert response.status_code == 200
        assert "黄金ETF华安" in response.text
        assert "K 线图" in response.text
