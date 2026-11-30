"""SignalService — 每日右侧趋势操作建议。

与回测共用 TrendAnalyzer 规则：
    1. 读取本地日线（12 只标的 + 510300），计算指标
    2. 用 510300 判断大盘状态，确定总仓位上限
    3. 对每只标的评估：建仓 / 加仓 / 减仓 / 清仓 / 持有
    4. 按本金与 0.5% 单笔风险计算建议数量，组合层面约束持仓数
    5. 保存 JSON，并回写持仓策略状态（止损、最高价、加仓/减仓标记）

决策在收盘后生成，用户次日开盘执行；与回测口径一致。

依赖约束（architecture §5）：
    signal 可依赖 commons + market + strategy + risk + storage + factor + ml。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

from qs.market.frames import load_adjusted_frame
from qs.market.market_regime import detect_regime
from qs.market.names import get_name
from qs.signal.portfolio import PortfolioManager
from qs.signal.scoring import potential_score
from qs.signal.types import (
    DailySignalReport,
    Holding,
    SignalConfig,
    SymbolAction,
)
from qs.strategy.builtin.trend_follow import (
    ACTION_ADD,
    ACTION_ENTRY,
    ACTION_EXIT,
    ACTION_HOLD,
    ACTION_NONE,
    ACTION_REDUCE,
    TrendAnalyzer,
    TrendConfig,
    TrendPosition,
)

__all__ = ["SignalService", "normalize_symbol"]

_DEFAULT_SIGNAL_DIR = Path("data/signals")
_DEFAULT_CONFIG_PATH = Path("signal/config.json")
_HUNDRED = 100

# 大盘状态 → 总仓位上限（与 backtest 保持一致）
_EXPOSURE_BY_REGIME: dict[str, float] = {
    "bullish": 0.80,
    "ranging": 0.50,
    "bearish": 0.20,
}

_ACTION_PRIORITY: dict[str, int] = {
    ACTION_EXIT: 0,
    ACTION_REDUCE: 1,
    ACTION_ADD: 2,
    ACTION_ENTRY: 3,
    ACTION_HOLD: 4,
    ACTION_NONE: 5,
}


def normalize_symbol(symbol: str) -> str:
    """把用户输入整理成 6 位数字代码；非法输入抛 ValueError。"""
    raw = symbol.strip().lower()
    if raw.startswith(("sh", "sz")):
        raw = raw[2:]
    if not raw.isdigit() or not 1 <= len(raw) <= 6:
        raise ValueError("标的代码应为 6 位数字，如 600519 或 518880")
    return raw.zfill(6)


@dataclass
class _Evaluation:
    """单只标的的评估中间结果。"""

    symbol: str
    close: float
    holding: Holding | None
    position: TrendPosition | None
    action: str
    quantity: int
    stop_price: float
    reason: str
    score: float
    volume_ratio: float
    potential: float


class SignalService:
    """每日右侧趋势信号服务。"""

    def __init__(
        self,
        config_path: Path | None = None,
        portfolio_dir: Path | None = None,
        signal_dir: Path | None = None,
        data_dir: Path | None = None,
    ) -> None:
        self._config_path = config_path or _DEFAULT_CONFIG_PATH
        self._portfolio_mgr = PortfolioManager(portfolio_dir)
        self._signal_dir = signal_dir or _DEFAULT_SIGNAL_DIR
        self._config = self._load_config()
        self._data_dir = data_dir if data_dir is not None else Path(self._config.data_dir)
        self._analyzer = TrendAnalyzer(
            TrendConfig(
                risk_per_trade=self._config.risk_per_trade,
                max_positions=self._config.max_positions,
            )
        )
        self._data_date = ""

    @property
    def config(self) -> SignalConfig:
        """当前配置。"""
        return self._config

    @property
    def analyzer(self) -> TrendAnalyzer:
        """趋势分析器（详情页复用同一套规则）。"""
        return self._analyzer

    def load_frames(self) -> dict[str, pd.DataFrame]:
        """加载并准备好交易池标的与大盘指数的日线。"""
        return self._load_frames()

    # ── 标的池管理 ──

    def add_symbol(self, symbol: str) -> str:
        """加入交易池；本地缺数据时自动下载。返回规范化代码。"""
        sym = normalize_symbol(symbol)
        if sym in self._config.symbols:
            raise ValueError(f"{sym} 已在标的池中")
        if sym == self._config.index_symbol:
            raise ValueError(f"{sym} 是大盘基准指数，不能加入交易池")
        self._ensure_data(sym)
        self._config.symbols = (*self._config.symbols, sym)
        self._save_config()
        return sym

    def remove_symbol(self, symbol: str) -> str:
        """从交易池移除；有持仓或只剩一只时拒绝。返回规范化代码。"""
        sym = normalize_symbol(symbol)
        if sym not in self._config.symbols:
            raise ValueError(f"{sym} 不在标的池中")
        if any(h.symbol == sym for h in self._portfolio_mgr.load()):
            raise ValueError(f"{sym} 还有持仓，请先在「持仓管理」移除持仓")
        remaining = tuple(s for s in self._config.symbols if s != sym)
        if not remaining:
            raise ValueError("至少需要保留一只标的")
        self._config.symbols = remaining
        self._save_config()
        return sym

    def _ensure_data(self, sym: str) -> None:
        """确保本地存在该标的日线；缺失时用 akshare 下载。"""
        path = self._data_dir / f"{sym}_day.parquet"
        if path.exists():
            return

        from qs.market.loaders.akshare_loader import AkshareDataLoader
        from qs.market.types import Timeframe
        from qs.storage.parquet_store import ParquetStore
        from qs.storage.validator import DataValidator

        path.parent.mkdir(parents=True, exist_ok=True)
        loader = AkshareDataLoader(ParquetStore(), DataValidator())
        start = "20180101"
        end = date.today().strftime("%Y%m%d")
        try:
            loader.download_and_store(sym, Timeframe.DAY, start, end, path)
        except Exception as exc:
            raise ValueError(f"下载 {sym} 数据失败：{exc}") from exc
        if not path.exists():
            raise ValueError(f"下载 {sym} 数据失败：未生成数据文件，请检查代码是否正确")

    def daily(self) -> DailySignalReport:
        """生成每日操作建议并保存。"""
        cfg = self._config
        frames = self._load_frames()
        index_df = frames[cfg.index_symbol]
        self._data_date = str(index_df["date"].iloc[-1].date())
        regime = self._detect_regime(index_df)
        cap = _EXPOSURE_BY_REGIME.get(regime, 0.5)

        holdings = {h.symbol: h for h in self._portfolio_mgr.load()}
        equity = cfg.capital
        positions: dict[str, TrendPosition] = {}
        evaluations: list[_Evaluation] = []

        for sym in cfg.symbols:
            df = frames[sym]
            idx = len(df) - 1
            close = float(df["close"].iloc[idx])
            holding = holdings.get(sym)
            position = self.build_position(holding, df) if holding else None
            if position is not None:
                positions[sym] = position

            decision = self._analyzer.evaluate(df, idx, position, regime)
            action, quantity = self.resolve_action(
                decision.action, position, equity, close, decision.stop_distance
            )
            evaluations.append(
                _Evaluation(
                    symbol=sym,
                    close=close,
                    holding=holding,
                    position=position,
                    action=action,
                    quantity=quantity,
                    stop_price=decision.stop_price,
                    reason=decision.reason,
                    score=decision.score,
                    volume_ratio=decision.volume_ratio,
                    potential=potential_score(df, idx, regime),
                )
            )

        exposure = sum(
            ev.position.quantity * ev.close for ev in evaluations if ev.position is not None
        )
        self._apply_portfolio_limits(evaluations, holdings, equity, cap, exposure, regime)

        actions = [
            SymbolAction(
                symbol=ev.symbol,
                name=get_name(ev.symbol),
                state="持有" if ev.holding is not None else "空仓",
                action=ev.action,
                quantity=ev.quantity,
                price=round(ev.close, 3),
                stop_price=round(ev.stop_price, 3),
                reason=ev.reason,
                score=round(ev.score, 4),
                volume_ratio=round(ev.volume_ratio, 2),
                potential=round(ev.potential, 1),
            )
            for ev in sorted(
                evaluations,
                key=lambda ev: (_ACTION_PRIORITY[ev.action], -ev.potential, -ev.score),
            )
        ]

        # 回写持仓策略状态（止损、最高价、加仓/减仓标记）
        for sym, holding in holdings.items():
            pos = positions.get(sym)
            if pos is not None:
                self._sync_holding(holding, pos)
        self._portfolio_mgr.save(list(holdings.values()))

        report = DailySignalReport(
            date=date.today().isoformat(),
            data_date=self._data_date,
            market_regime=regime,
            position_cap=cap,
            capital=cfg.capital,
            equity=equity,
            actions=actions,
        )
        self._save_report(report)
        return report

    # ── 数据 ──

    def _load_frames(self) -> dict[str, pd.DataFrame]:
        frames: dict[str, pd.DataFrame] = {}
        for sym in (*self._config.symbols, self._config.index_symbol):
            path = self._data_dir / f"{sym}_day.parquet"
            if not path.exists():
                raise FileNotFoundError(f"缺少数据：{path}，请先运行 qs download 下载日线数据")
            frames[sym] = self._analyzer.prepare(load_adjusted_frame(path))
        return frames

    @staticmethod
    def _detect_regime(index_df: pd.DataFrame) -> str:
        result = detect_regime(index_df["close"])
        return result.regime.value

    # ── 规则与仓位 ──

    def resolve_action(
        self,
        action: str,
        position: TrendPosition | None,
        equity: float,
        close: float,
        stop_distance: float,
    ) -> tuple[str, int]:
        """把分析器动作转换为可执行动作与数量。"""
        if action == ACTION_ENTRY:
            return action, self._analyzer.size_entry(equity, close, stop_distance)
        if position is None:
            return ACTION_NONE, 0
        if action == ACTION_EXIT:
            return action, position.quantity
        if action == ACTION_REDUCE:
            qty = (position.quantity // 2 // _HUNDRED) * _HUNDRED
            return action, qty if qty >= _HUNDRED else position.quantity
        if action == ACTION_ADD:
            return action, self._analyzer.size_add(equity, close, position)
        return ACTION_HOLD, 0

    def _apply_portfolio_limits(
        self,
        evaluations: list[_Evaluation],
        holdings: dict[str, Holding],
        equity: float,
        cap: float,
        exposure: float,
        regime: str,
    ) -> None:
        """建仓候选按强度排序，受持仓数与总仓位上限约束。"""
        cfg = self._config
        # 只统计交易池内的持仓占用名额，池外旧持仓不影响新仓
        pool_holdings = sum(1 for sym in holdings if sym in cfg.symbols)
        slots = cfg.max_positions - pool_holdings
        cap_value = equity * cap

        for ev in evaluations:
            if ev.action == ACTION_ENTRY and ev.quantity < _HUNDRED:
                ev.action = ACTION_NONE
                ev.reason = "资金不足：按 0.5% 风险预算买不起一手，跳过"

        entry_evals = sorted(
            (ev for ev in evaluations if ev.action == ACTION_ENTRY),
            key=lambda ev: (ev.score, ev.volume_ratio),
            reverse=True,
        )
        for ev in entry_evals:
            value = ev.quantity * ev.close
            if slots <= 0:
                ev.action = ACTION_NONE
                ev.reason = f"组合已满仓（最多 {cfg.max_positions} 只），暂不建仓"
                continue
            if exposure + value > cap_value:
                ev.action = ACTION_NONE
                ev.reason = f"总仓位将超过 {cap:.0%} 上限，暂不建仓"
                continue
            slots -= 1
            exposure += value

        for ev in evaluations:
            if ev.action == ACTION_NONE and not ev.reason:
                ev.reason = self._no_signal_reason(regime)

    @staticmethod
    def _no_signal_reason(regime: str) -> str:
        if regime == "bearish":
            return "大盘熊市，只管理持仓、不建新仓"
        return "未满足右侧突破条件（趋势/突破/量能），继续等待"

    def build_position(self, holding: Holding, df: pd.DataFrame) -> TrendPosition:
        """从持仓记录恢复策略状态；缺失时用数据补齐。"""
        stop_distance = holding.initial_stop_distance
        if stop_distance <= 0:
            stop_distance = self._estimate_stop_distance(holding, df)
        stop_price = holding.stop_price
        if stop_price <= 0:
            stop_price = holding.entry_price - stop_distance
        return TrendPosition(
            entry_price=holding.entry_price,
            entry_date=holding.entry_date,
            quantity=holding.quantity,
            initial_quantity=holding.initial_quantity or holding.quantity,
            initial_stop_distance=stop_distance,
            stop_price=stop_price,
            avg_cost=holding.avg_cost or holding.entry_price,
            highest_high=holding.highest_high or holding.entry_price,
            added=holding.added,
            reduced=holding.reduced,
            below_ma20_count=holding.below_ma20_count,
        )

    def _estimate_stop_distance(self, holding: Holding, df: pd.DataFrame) -> float:
        """按买入日 ATR 估算初始止损距离；找不到买入日用最新 ATR。"""
        dates = pd.to_datetime(df["date"])
        matches = df.index[dates == pd.Timestamp(holding.entry_date)]
        row = df.loc[matches[0]] if len(matches) else df.iloc[-1]
        atr = row["atr"]
        if pd.isna(atr):
            return holding.entry_price * 0.10
        return self._analyzer.stop_distance(holding.entry_price, float(atr))

    @staticmethod
    def _sync_holding(holding: Holding, position: TrendPosition) -> None:
        holding.initial_quantity = position.initial_quantity
        holding.initial_stop_distance = position.initial_stop_distance
        holding.stop_price = position.stop_price
        holding.avg_cost = position.avg_cost
        holding.highest_high = position.highest_high
        holding.added = position.added
        holding.reduced = position.reduced
        holding.below_ma20_count = position.below_ma20_count

    # ── 配置与输出 ──

    def _load_config(self) -> SignalConfig:
        """加载配置文件，不存在则自动创建默认配置。"""
        if self._config_path.exists():
            try:
                text = self._config_path.read_text(encoding="utf-8")
                return SignalConfig.from_dict(json.loads(text))
            except (json.JSONDecodeError, TypeError, ValueError):
                pass

        cfg = SignalConfig()
        self._config = cfg
        self._save_config()
        return cfg

    def _save_config(self) -> None:
        """把当前配置写回 JSON。"""
        self._config_path.parent.mkdir(parents=True, exist_ok=True)
        self._config_path.write_text(
            json.dumps(self._config.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def _save_report(self, report: DailySignalReport) -> Path:
        """保存信号报告到 JSON 文件。"""
        self._signal_dir.mkdir(parents=True, exist_ok=True)
        path = self._signal_dir / f"{report.date}.json"
        data = {
            "date": report.date,
            "data_date": report.data_date,
            "market_regime": report.market_regime,
            "position_cap": report.position_cap,
            "capital": report.capital,
            "equity": report.equity,
            "actions": [
                {
                    "symbol": a.symbol,
                    "name": a.name,
                    "state": a.state,
                    "action": a.action,
                    "quantity": a.quantity,
                    "price": a.price,
                    "stop_price": a.stop_price,
                    "reason": a.reason,
                    "score": a.score,
                    "volume_ratio": a.volume_ratio,
                    "potential": a.potential,
                }
                for a in report.actions
            ],
        }
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return path
