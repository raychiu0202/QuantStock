"""Dashboard API — 实时状态 + 回测历史管理。

提供 REST API 供前端或外部系统查询：
- 实时持仓、盈亏、风控状态
- 回测历史列表、详情、对比

依赖约束（architecture §5）：
    web 可依赖所有模块。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Query

__all__ = ["router"]

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

# 内存存储（后续可换 SQLite/Redis）
_backtest_history: list[dict[str, Any]] = []


@router.get("/status")
async def get_status() -> dict[str, Any]:
    """获取系统状态。"""
    return {
        "status": "running",
        "timestamp": datetime.now().isoformat(),
        "backtests_run": len(_backtest_history),
    }


@router.get("/positions")
async def get_positions() -> dict[str, Any]:
    """获取当前持仓（模拟盘/实盘）。

    Phase 3 预留：后续接入 TradingEngine 后自动填充实时数据。
    """
    return {
        "timestamp": datetime.now().isoformat(),
        "positions": [],
        "total_value": 0.0,
        "cash": 0.0,
    }


@router.get("/signals/recent")
async def get_recent_signals() -> dict[str, Any]:
    """获取最近交易信号。

    Phase 3 预留：后续接入 TradingEngine 后返回真实信号。
    """
    return {
        "timestamp": datetime.now().isoformat(),
        "signals": [],
    }


@router.get("/risk")
async def get_risk_status() -> dict[str, Any]:
    """获取风控状态。

    Phase 3 预留：后续接入 LiveRiskManager 后返回真实风控状态。
    """
    return {
        "timestamp": datetime.now().isoformat(),
        "daily_orders": 0,
        "heartbeat_ok": True,
        "circuit_breaker_triggered": [],
    }


@router.get("/history")
async def list_backtest_history() -> dict[str, Any]:
    """列出回测历史。"""
    return {
        "count": len(_backtest_history),
        "backtests": _backtest_history,
    }


@router.post("/history")
async def save_backtest(backtest: dict[str, Any]) -> dict[str, Any]:
    """保存回测结果到历史。"""
    entry = {
        "id": len(_backtest_history) + 1,
        "saved_at": datetime.now().isoformat(),
        **backtest,
    }
    _backtest_history.append(entry)
    return {"status": "saved", "id": entry["id"]}


@router.get("/history/compare")
async def compare_backtests(
    ids: str = Query(..., description="逗号分隔的回测 ID"),
) -> dict[str, Any]:
    """对比多次回测。

    Args:
        ids: 逗号分隔的回测 ID（如 "1,2,3"）。
    """
    id_list = [int(i) for i in ids.split(",") if i.strip()]
    results = []
    for entry in _backtest_history:
        if entry["id"] in id_list:
            results.append(entry)
    return {"count": len(results), "backtests": results}


@router.get("/history/{backtest_id}")
async def get_backtest_detail(backtest_id: int) -> dict[str, Any]:
    """查看回测详情。"""
    for entry in _backtest_history:
        if entry["id"] == backtest_id:
            return entry
    return {"error": f"回测 #{backtest_id} 不存在"}
