"""标的名称服务测试 — 缓存、刷新、网络失败降级。"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from qs.market import names


@pytest.fixture(autouse=True)
def _reset_names(monkeypatch: pytest.MonkeyPatch) -> None:
    """每个用例重置模块级缓存，避免互相污染。"""
    monkeypatch.setattr(names, "_names", None)


def _write_cache(path: Path, data: dict[str, str]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _make_stale(path: Path) -> None:
    old = time.time() - 8 * 24 * 3600
    os.utime(path, (old, old))


class TestLoadNames:
    def test_uses_fresh_cache_without_network(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        cache = tmp_path / "names.json"
        _write_cache(cache, {"600000": "浦发银行"})

        def _boom() -> dict[str, str]:
            raise AssertionError("缓存新鲜时不应联网")

        monkeypatch.setattr(names, "_fetch_names", _boom)
        result = names.load_names(cache)

        assert result["600000"] == "浦发银行"
        assert result["518880"] == "黄金ETF华安"  # 内置兜底

    def test_stale_cache_refreshes_and_writes(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        cache = tmp_path / "names.json"
        _write_cache(cache, {"600000": "浦发银行"})
        _make_stale(cache)
        monkeypatch.setattr(names, "_fetch_names", lambda: {"600519": "贵州茅台"})

        result = names.load_names(cache)

        assert result["600519"] == "贵州茅台"
        assert result["600000"] == "浦发银行"  # 旧缓存保留
        assert json.loads(cache.read_text(encoding="utf-8")) == {"600519": "贵州茅台"}

    def test_network_failure_falls_back(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        cache = tmp_path / "names.json"
        _write_cache(cache, {"600000": "浦发银行"})
        _make_stale(cache)
        monkeypatch.setattr(names, "_fetch_names", lambda: {})

        result = names.load_names(cache)

        assert result["600000"] == "浦发银行"
        assert result.get("600036", "") == ""  # 未知标的
        assert result["159740"] == "恒生科技ETF大成"

    def test_missing_cache_uses_fetch(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        cache = tmp_path / "nested" / "names.json"
        monkeypatch.setattr(names, "_fetch_names", lambda: {"300750": "宁德时代"})

        result = names.load_names(cache)

        assert result["300750"] == "宁德时代"
        assert cache.exists()


class TestAccessors:
    def test_get_name_unknown_returns_empty(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(names, "_names", {"518880": "黄金ETF华安"})
        assert names.get_name("518880") == "黄金ETF华安"
        assert names.get_name("999999") == ""

    def test_get_names_batch(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(names, "_names", {"518880": "黄金ETF华安"})
        result = names.get_names_batch(["518880", "999999"])
        assert result == {"518880": "黄金ETF华安", "999999": ""}

    def test_refresh_names(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        cache = tmp_path / "names.json"
        monkeypatch.setattr(names, "_fetch_names", lambda: {"601398": "工商银行"})
        result = names.refresh_names(cache)
        assert result["601398"] == "工商银行"
        assert json.loads(cache.read_text(encoding="utf-8")) == {"601398": "工商银行"}
