"""趋势交易页面测试 — 动作表、K 线、详情页、路由。"""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from qs.signal.detail import Condition, SymbolDetail
from qs.signal.types import Holding
from qs.strategy.builtin.trend_follow import TrendAnalyzer
from qs.web.app import app
from qs.web.kline import aggregate_bars, render_kline_svg
from qs.web.signal_pages import (
    _build_detail_error,
    _build_detail_page,
    _render_action_table,
    _render_symbol_pool,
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
                "potential": 68.5,
            }
        ]
        html = _render_action_table(actions, {}, [], 100_000.0)
        assert "黄金ETF华安" in html
        assert "/signal/detail/518880" in html
        assert "详情" in html
        assert "建仓买入" in html
        assert "68.5" in html

    def test_falls_back_to_name_map(self) -> None:
        actions: list[dict[str, object]] = [
            {"symbol": "518880", "action": "none", "reason": "等待"}
        ]
        html = _render_action_table(actions, {"518880": "黄金ETF华安"}, [], 100_000.0)
        assert "黄金ETF华安" in html

    def test_sortable_attributes(self) -> None:
        actions: list[dict[str, object]] = [
            {"symbol": "518880", "action": "none", "reason": "等待", "potential": 55.0}
        ]
        html = _render_action_table(actions, {}, [], 100_000.0)
        assert "data-sortable" in html
        assert 'data-key="potential"' in html
        assert 'data-type="num"' in html

    def test_shows_holding_pnl_and_weight(self) -> None:
        actions: list[dict[str, object]] = [
            {"symbol": "518880", "action": "hold", "price": 11.0, "reason": "持有"}
        ]
        holding = Holding(symbol="518880", entry_price=10.0, quantity=1000, entry_date="2026-01-05")
        html = _render_action_table(actions, {}, [holding], 100_000.0)
        assert "+1,000" in html
        assert "11.0%" in html


class TestSymbolPool:
    def test_renders_chips_with_remove(self) -> None:
        html = _render_symbol_pool(["518880"], {"518880": "黄金ETF华安"})
        assert "黄金ETF华安" in html
        assert "removeWatchSymbol('518880')" in html
        assert "watch-symbol" in html


class TestSymbolApi:
    def test_add_symbol_route(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(
            "qs.web.signal_pages._add_symbol_sync", lambda symbol: f"已加入 {symbol}"
        )
        client = TestClient(app)
        response = client.post("/api/signal/symbols/add?symbol=600519")
        assert response.status_code == 200
        assert response.json() == {"ok": True, "message": "已加入 600519"}

    def test_remove_symbol_route_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def boom(symbol: str) -> str:
            raise ValueError("还有持仓")

        monkeypatch.setattr("qs.web.signal_pages._remove_symbol_sync", boom)
        client = TestClient(app)
        response = client.post("/api/signal/symbols/remove?symbol=600519")
        assert response.status_code == 200
        assert response.json() == {"ok": False, "error": "还有持仓"}


class TestKline:
    def test_renders_svg(self) -> None:
        svg = render_kline_svg(_bars().tail(60))
        assert "<svg" in svg
        assert "MA20" in svg
        assert "MA60" in svg
        assert "<rect" in svg
        assert "polyline" in svg

    def test_hover_hits_and_tooltip(self) -> None:
        svg = render_kline_svg(_bars().tail(60))
        assert 'class="kline-hit"' in svg
        assert "data-date=" in svg
        assert "data-close=" in svg
        assert 'class="kline-tip"' in svg
        assert "mousemove" in svg

    def test_empty_frame(self) -> None:
        html = render_kline_svg(pd.DataFrame())
        assert "暂无行情数据" in html

    def test_aggregate_weekly_ohlcv(self) -> None:
        daily = _bars().head(9)
        weekly = aggregate_bars(daily, "week")
        assert len(weekly) == 2
        first = daily.head(4)
        assert weekly["open"].iloc[0] == pytest.approx(float(first["open"].iloc[0]))
        assert weekly["high"].iloc[0] == pytest.approx(float(first["high"].max()))
        assert weekly["low"].iloc[0] == pytest.approx(float(first["low"].min()))
        assert weekly["close"].iloc[0] == pytest.approx(float(first["close"].iloc[-1]))
        assert weekly["volume"].iloc[0] == pytest.approx(float(first["volume"].sum()))

    def test_aggregate_monthly(self) -> None:
        monthly = aggregate_bars(_bars(), "month")
        assert len(monthly) >= 1
        assert {"date", "open", "high", "low", "close", "volume"} <= set(monthly.columns)

    def test_aggregate_day_passthrough(self) -> None:
        daily = _bars().head(10)
        assert aggregate_bars(daily, "day") is daily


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

    def test_chart_controls(self) -> None:
        html = _build_detail_page(_detail())
        assert "chart-controls" in html
        assert "period=week" in html
        assert "period=month" in html
        assert "span=250" in html

    def test_week_period_title(self) -> None:
        html = _build_detail_page(_detail(), period="week", span=60)
        assert "K 线图（周线" in html
        assert 'class="active">周线</a>' in html

    def test_low_price_three_decimals(self) -> None:
        from dataclasses import replace

        detail = replace(_detail(), price=0.457, stop_price=0.412)
        html = _build_detail_page(detail)
        assert "0.457" in html
        assert "0.412" in html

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

    def test_route_week_query(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("qs.web.signal_pages.build_symbol_detail", lambda symbol: _detail())
        client = TestClient(app)
        response = client.get("/signal/detail/518880?period=week&span=60")
        assert response.status_code == 200
        assert "K 线图（周线" in response.text

    def test_route_invalid_query_falls_back(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("qs.web.signal_pages.build_symbol_detail", lambda symbol: _detail())
        client = TestClient(app)
        response = client.get("/signal/detail/518880?period=bad&span=999")
        assert response.status_code == 200
        assert "K 线图（日线" in response.text
