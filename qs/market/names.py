"""标的名称服务 — 股票 + ETF 中文名，本地缓存。

名称仅用于展示，获取失败不影响交易逻辑：
    1. 读取 data/stock_names.json（7 天有效）
    2. 过期或缺失时从 akshare 拉取股票列表 + 新浪 ETF 列表并刷新缓存
    3. 网络失败时退回旧缓存或内置的 12 只标的兜底名称

依赖约束（architecture §5）：
    market 可依赖 commons + storage，不依赖其他业务模块。
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

__all__ = ["get_name", "get_names_batch", "load_names", "refresh_names"]

_DEFAULT_CACHE_PATH = Path("data/stock_names.json")
_TTL_SECONDS = 7 * 24 * 3600

# 离线兜底：用户指定标的池的已知名称（来源：新浪 ETF / 东财股票列表）
_FALLBACK_NAMES: dict[str, str] = {
    "159740": "恒生科技ETF大成",
    "159851": "金融科技ETF华宝",
    "159869": "游戏ETF华夏",
    "516160": "新能源ETF南方",
    "515880": "通信ETF国泰",
    "518880": "黄金ETF华安",
    "561100": "消费电子ETF富国",
    "000592": "平潭发展",
    "600601": "方正科技",
    "600021": "上海电力",
    "000547": "航天发展",
    "600410": "华胜天成",
}

_lock = threading.Lock()
_names: dict[str, str] | None = None


def load_names(cache_path: Path | None = None) -> dict[str, str]:
    """返回名称字典；必要时刷新缓存。"""
    global _names
    with _lock:
        if _names is not None:
            return _names

        path = cache_path or _DEFAULT_CACHE_PATH
        cached = _read_cache(path)
        if cached and _is_fresh(path):
            _names = {**_FALLBACK_NAMES, **cached}
            return _names

        fetched = _fetch_names()
        if fetched:
            merged = {**_FALLBACK_NAMES, **cached, **fetched}
            _write_cache(path, fetched)
            _names = merged
        else:
            _names = {**_FALLBACK_NAMES, **cached}
        return _names


def get_name(symbol: str) -> str:
    """返回单个标的中文名，未知返回空字符串。"""
    return load_names().get(symbol, "")


def get_names_batch(symbols: list[str]) -> dict[str, str]:
    """批量返回中文名。"""
    names = load_names()
    return {s: names.get(s, "") for s in symbols}


def refresh_names(cache_path: Path | None = None) -> dict[str, str]:
    """强制刷新名称缓存。"""
    global _names
    fetched = _fetch_names()
    with _lock:
        path = cache_path or _DEFAULT_CACHE_PATH
        if fetched:
            _write_cache(path, fetched)
        _names = {**_FALLBACK_NAMES, **(fetched or _read_cache(path))}
        return _names


# ── 内部 ──


def _read_cache(path: Path) -> dict[str, str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items()}


def _write_cache(path: Path, names: dict[str, str]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(names, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError:
        pass


def _is_fresh(path: Path) -> bool:
    try:
        return time.time() - path.stat().st_mtime < _TTL_SECONDS
    except OSError:
        return False


def _fetch_names() -> dict[str, str]:
    """从 akshare 拉取股票与 ETF 名称；失败返回空字典。"""
    names: dict[str, str] = {}
    try:
        import akshare as ak  # type: ignore[import-untyped]

        stocks = ak.stock_info_a_code_name()
        for code, name in zip(stocks["code"].astype(str), stocks["name"], strict=False):
            names[code.zfill(6)] = str(name)
    except Exception:
        pass

    try:
        import akshare as ak  # type: ignore[import-untyped]

        etfs = ak.fund_etf_category_sina(symbol="ETF基金")
        for code, name in zip(etfs["代码"].astype(str), etfs["名称"], strict=False):
            names[code[2:].zfill(6)] = str(name)
    except Exception:
        pass

    return names
