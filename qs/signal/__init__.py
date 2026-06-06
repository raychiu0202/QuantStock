"""实战信号服务 — 每日操作建议。

依赖约束（architecture §5）：
    signal 可依赖 commons + market + strategy + risk + storage + factor + ml；
    不可依赖 backtest + broker + execution + reporting + web + simulation。
"""

from qs.signal.service import SignalService

__all__ = ["SignalService"]
