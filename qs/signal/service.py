"""SignalService — 每日实战信号服务。

核心流程（daily() 五步）：
    1. 读取用户持仓（portfolio.json）
    2. 拉取大盘数据 → 判断市场状态
    3. 对持仓逐只检查止损止盈
    4. ML 选股打分（可选，降级时跳过）
    5. 综合输出 DailySignalReport + 保存 JSON

依赖约束（architecture §5）：
    signal 可依赖 commons + market + strategy + risk + storage + factor + ml。
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pandas as pd

from qs.commons.types import Symbol
from qs.risk.stop_loss import StopLossConfig, StopLossManager
from qs.signal.portfolio import PortfolioManager
from qs.signal.types import (
    BuySignal,
    DailySignalReport,
    Holding,
    HoldingStatus,
    SellSignal,
    SignalConfig,
)

__all__ = ["SignalService"]

_DEFAULT_SIGNAL_DIR = Path("data/signals")
_DEFAULT_CONFIG_PATH = Path("signal/config.json")

# 市场状态 → 建议仓位比例
_REGIME_POSITION_MAP: dict[str, float] = {
    "bullish": 0.8,
    "ranging": 0.3,
    "bearish": 0.0,
}


class SignalService:
    """每日实战信号服务。"""

    def __init__(
        self,
        config_path: Path | None = None,
        portfolio_dir: Path | None = None,
        signal_dir: Path | None = None,
    ) -> None:
        self._config_path = config_path or _DEFAULT_CONFIG_PATH
        self._portfolio_mgr = PortfolioManager(portfolio_dir)
        self._signal_dir = signal_dir or _DEFAULT_SIGNAL_DIR
        self._config = self._load_config()
        self._data_date: str = ""  # 最新数据日期

    @property
    def config(self) -> SignalConfig:
        """当前配置。"""
        return self._config

    def daily(self) -> DailySignalReport:
        """执行每日信号分析。

        Returns:
            DailySignalReport 包含买入/卖出信号和持仓状态。
        """
        today = date.today().isoformat()
        holdings = self._portfolio_mgr.load()

        # Step 2: 判断大盘状态
        regime, regime_display = self._detect_market_regime()
        position_pct = _REGIME_POSITION_MAP.get(regime, 0.3)

        # Step 3: 持仓止损止盈检查
        sell_signals, holding_statuses = self._check_holdings(holdings)

        # Step 4: ML 选股（仅非熊市且有空余仓位时）
        buy_signals: list[BuySignal] = []
        if regime != "bearish":
            buy_signals = self._ml_stock_picking(holdings, position_pct)

        report = DailySignalReport(
            date=today,
            market_regime=regime,
            suggested_position_pct=position_pct,
            buy_signals=buy_signals,
            sell_signals=sell_signals,
            holdings_status=holding_statuses,
        )

        # Step 5: 保存 JSON
        self._save_report(report)

        return report

    def _load_config(self) -> SignalConfig:
        """加载配置文件，不存在则自动创建默认配置。"""
        if self._config_path.exists():
            try:
                text = self._config_path.read_text(encoding="utf-8")
                return SignalConfig.from_dict(json.loads(text))
            except (json.JSONDecodeError, TypeError, ValueError):
                pass

        cfg = SignalConfig()
        self._config_path.parent.mkdir(parents=True, exist_ok=True)
        self._config_path.write_text(
            json.dumps(cfg.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return cfg

    def _detect_market_regime(self) -> tuple[str, str]:
        """拉取大盘数据并判断市场状态。

        Returns:
            (regime_value, display_text) — 如 ("ranging", "震荡")
        """
        from qs.market.market_regime import detect_regime

        df = self._fetch_index_data(self._config.index_code)
        if df is None or len(df) < 120:
            return "ranging", "震荡（数据不足）"

        result = detect_regime(df["close"])
        regime = result.regime.value
        cn_map = {"bullish": "牛市", "bearish": "熊市", "ranging": "震荡"}
        display = cn_map.get(regime, regime)
        return regime, display

    def _fetch_index_data(self, index_code: str) -> pd.DataFrame | None:
        """从 BaoStock 拉取指数日线数据。"""
        try:
            import baostock as bs  # type: ignore[import-untyped]

            bs.login()
            try:
                rs = bs.query_history_k_data_plus(
                    index_code,
                    "date,close,high,low",
                    start_date="2024-01-01",
                    end_date="2099-12-31",
                    frequency="d",
                )
                rows: list[list[str]] = []
                while rs.error_code == "0" and rs.next():
                    rows.append(rs.get_row_data())
            finally:
                bs.logout()

            if not rows:
                return None

            df = pd.DataFrame(rows, columns=["date", "close", "high", "low"])
            for col in ("close", "high", "low"):
                df[col] = pd.to_numeric(df[col], errors="coerce")
            df = df.dropna(subset=["close"])
            return df
        except Exception:
            return None

    def _check_holdings(
        self, holdings: list[Holding]
    ) -> tuple[list[SellSignal], list[HoldingStatus]]:
        """逐只检查持仓止损止盈。"""
        if not holdings:
            return [], []

        stop_cfg = StopLossConfig(
            stop_loss_pct=self._config.stop_loss_pct,
            take_profit_pct=self._config.take_profit_pct,
            trailing_stop_pct=self._config.trailing_stop_pct,
            use_trailing=True,
        )
        manager = StopLossManager(stop_cfg)

        sells: list[SellSignal] = []
        statuses: list[HoldingStatus] = []

        for h in holdings:
            current_price = self._get_latest_price(h.symbol)
            if current_price is None:
                continue

            # 注册买入信息
            sym = Symbol(h.symbol)
            manager.on_buy(sym, h.entry_price, h.quantity)
            trigger = manager.check(sym, current_price, current_price)
            stop_price = manager.stop_price(sym)
            stop_price_val = stop_price if stop_price is not None else 0.0

            pnl_pct = (current_price - h.entry_price) / h.entry_price if h.entry_price > 0 else 0.0

            if trigger:
                sells.append(
                    SellSignal(
                        symbol=h.symbol,
                        name=self._symbol_name(h.symbol),
                        reason=trigger,
                        quantity=h.quantity,
                        current_price=current_price,
                        entry_price=h.entry_price,
                        pnl_pct=pnl_pct,
                    )
                )
            else:
                # 判断状态：接近止损线 → warning
                status = self._holding_status(current_price, stop_price_val)
                statuses.append(
                    HoldingStatus(
                        symbol=h.symbol,
                        name=self._symbol_name(h.symbol),
                        entry_price=h.entry_price,
                        current_price=current_price,
                        pnl_pct=pnl_pct,
                        stop_loss_price=stop_price_val,
                        status=status,
                    )
                )
            manager.on_sell(sym)

        return sells, statuses

    def _ml_stock_picking(self, holdings: list[Holding], position_pct: float) -> list[BuySignal]:
        """用 ML 模型对全市场打分，选出 Top-N 买入建议。

        无因子数据或无模型时降级为空列表（不报错）。
        """
        try:
            return self._do_ml_pick(holdings, position_pct)
        except Exception:
            return []

    def _do_ml_pick(self, holdings: list[Holding], position_pct: float) -> list[BuySignal]:
        """执行 ML 选股（内部方法，异常由外层捕获）。"""
        from qs.factor.pipeline import FactorPipeline
        from qs.factor.store import FactorStore
        from qs.ml.cross_sectional_trainer import CrossSectionalTrainer
        from qs.ml.types import MLConfig, ModelType
        from qs.storage.paths import StoragePath

        paths = StoragePath()
        store = FactorStore(paths.factors_dir)
        pipeline = FactorPipeline(store)

        # 获取股票池
        holding_symbols = {h.symbol for h in holdings}
        sym_list = self._load_universe_symbols()
        if not sym_list:
            return []

        panel = pipeline.load_panel(sym_list, "day", forward_period=20)
        if panel.n_rows == 0:
            return []

        # 训练或评分
        mt = ModelType.LIGHTGBM if self._config.model_type == "lightgbm" else ModelType.XGBOOST
        cfg = MLConfig(
            model_type=mt,
            feature_columns=panel.factor_names,
            target_column="forward_return",
            n_estimators=100,
            learning_rate=0.05,
        )
        trainer = CrossSectionalTrainer(cfg)
        trainer.train(panel.df)

        scores = trainer.score(panel.df, top_n=self._config.n_stocks)

        buy_signals: list[BuySignal] = []
        for sc in scores:
            if sc.symbol in holding_symbols:
                continue
            price = self._get_latest_price(sc.symbol)
            if price is None or price <= 0:
                continue

            stop_price = price * (1 - self._config.stop_loss_pct)
            qty = self._calc_quantity(price)
            if qty <= 0:
                continue

            buy_signals.append(
                BuySignal(
                    symbol=sc.symbol,
                    name=self._symbol_name(sc.symbol),
                    score=sc.score,
                    rank=sc.rank,
                    reason=f"ML评分排名#{sc.rank}（得分 {sc.score:.2f}）",
                    suggested_quantity=qty,
                    suggested_price=price,
                    stop_loss_price=round(stop_price, 2),
                    position_pct=self._config.fixed_position_pct,
                )
            )

        return buy_signals

    def _load_universe_symbols(self) -> list[str]:
        """加载股票池成分股代码列表。"""
        try:
            from qs.market.universe import HS300, ZZ500

            factory = {"hs300": HS300, "zz500": ZZ500}.get(self._config.universe, HS300)
            uv = factory()
            return [str(s) for s in uv.symbols()]
        except Exception:
            return []

    def _get_latest_price(self, symbol_str: str) -> float | None:
        """获取标的最新的收盘价（从本地 Parquet）。"""
        try:
            from qs.storage.parquet_store import ParquetStore
            from qs.storage.paths import StoragePath

            sym = Symbol(symbol_str)
            paths = StoragePath()
            store = ParquetStore()

            data_path = paths.adjusted_parquet(sym, "day")
            if not data_path.exists():
                data_path = paths.raw_parquet(sym, "day")
            if not data_path.exists():
                return None

            df = store.load(data_path)
            if df.empty:
                return None
            # 记录最新数据日期
            if "date" in df.columns:
                self._data_date = str(df["date"].iloc[-1])
            return float(df["close"].iloc[-1])
        except Exception:
            return None

    def _calc_quantity(self, price: float) -> int:
        """根据固定仓位比例计算建议买入数量。"""
        notional = 100000.0 * self._config.fixed_position_pct  # 假设 10 万本金
        qty = int(notional / price)
        return (qty // 100) * 100

    def _symbol_name(self, symbol: str) -> str:
        """获取标的名称。优先用 akshare 缓存，失败返回代码。"""
        try:
            from qs.web.data_pages import _get_stock_name

            name = _get_stock_name(symbol)
            return name if name else symbol
        except Exception:
            return symbol

    @staticmethod
    def _holding_status(current_price: float, stop_price: float) -> str:
        """判断持仓安全状态。"""
        if stop_price <= 0:
            return "safe"
        distance = (current_price - stop_price) / stop_price
        if distance < 0.02:
            return "danger"
        if distance < 0.05:
            return "warning"
        return "safe"

    def _save_report(self, report: DailySignalReport) -> Path:
        """保存信号报告到 JSON 文件。"""
        self._signal_dir.mkdir(parents=True, exist_ok=True)
        path = self._signal_dir / f"{report.date}.json"

        data = {
            "date": report.date,
            "data_date": self._data_date,
            "market_regime": report.market_regime,
            "suggested_position_pct": report.suggested_position_pct,
            "buy_signals": [
                {
                    "symbol": s.symbol,
                    "name": s.name,
                    "score": s.score,
                    "rank": s.rank,
                    "reason": s.reason,
                    "suggested_quantity": s.suggested_quantity,
                    "suggested_price": s.suggested_price,
                    "stop_loss_price": s.stop_loss_price,
                    "position_pct": s.position_pct,
                }
                for s in report.buy_signals
            ],
            "sell_signals": [
                {
                    "symbol": s.symbol,
                    "name": s.name,
                    "reason": s.reason,
                    "quantity": s.quantity,
                    "current_price": s.current_price,
                    "entry_price": s.entry_price,
                    "pnl_pct": round(s.pnl_pct, 4),
                }
                for s in report.sell_signals
            ],
            "holdings_status": [
                {
                    "symbol": s.symbol,
                    "name": s.name,
                    "entry_price": s.entry_price,
                    "current_price": s.current_price,
                    "pnl_pct": round(s.pnl_pct, 4),
                    "stop_loss_price": s.stop_loss_price,
                    "status": s.status,
                }
                for s in report.holdings_status
            ],
        }

        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return path
