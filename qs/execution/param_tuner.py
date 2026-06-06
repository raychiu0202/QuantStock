"""策略参数自动优化 — 用 Optuna 搜索最优参数。

目标：让用户不用手动调参，系统自动找到最好的均线周期、ATR 倍数等。

使用方式（CLI）::

    qs tune --strategy trend_breakout --symbol 600519 --trials 50

使用方式（代码）::

    from qs.execution.param_tuner import ParamTuner

    tuner = ParamTuner(strategy_name="trend_breakout", symbol="600519")
    result = tuner.tune(n_trials=50)
    print(f"最优参数: {result.best_params}")
    print(f"最优夏普: {result.best_sharpe:.2f}")

依赖约束（architecture §5）：
    execution 可依赖所有模块。
"""

from __future__ import annotations

from dataclasses import dataclass, field

import optuna

from qs.commons.types import Symbol
from qs.strategy.registry import get_strategy_class

__all__ = ["ParamTuner", "TuneResult"]

# 每个策略的可搜索参数空间
_PARAM_SPACES: dict[str, dict[str, tuple[str, float, float, float]]] = {
    "trend_breakout": {
        "breakout_period": ("int", 5, 40, 5),
        "volume_ratio_threshold": ("float", 1.0, 3.0, 0.5),
        "trailing_stop_pct": ("float", 1.0, 10.0, 1.0),
    },
    "bollinger_revert": {
        "bb_period": ("int", 10, 40, 5),
        "rsi_oversold": ("float", 15.0, 40.0, 5.0),
        "trailing_stop_pct": ("float", 1.0, 10.0, 1.0),
    },
    "combined": {
        "tb_breakout_period": ("int", 5, 30, 5),
        "br_rsi_oversold": ("float", 15.0, 40.0, 5.0),
    },
    "momentum": {
        "roc_period": ("int", 5, 30, 5),
        "roc_threshold": ("float", 1.0, 15.0, 1.0),
        "trailing_stop_pct": ("float", 1.0, 10.0, 1.0),
    },
    "ma_cross": {
        "fast_period": ("int", 3, 20, 1),
        "slow_period": ("int", 10, 60, 5),
    },
}


@dataclass(frozen=True)
class TuneResult:
    """参数优化结果。"""

    strategy_name: str
    best_params: dict[str, int | float]
    best_sharpe: float
    best_return: float
    n_trials: int
    trials: list[dict[str, object]] = field(default_factory=list)


class ParamTuner:
    """策略参数自动优化器。

    用 Optuna 的 TPE 采样器搜索最优参数组合，
    目标函数为夏普比率（越高越好）。
    """

    def __init__(
        self,
        strategy_name: str,
        symbol: str,
        start: str = "2023-01-01",
        end: str = "2025-12-31",
        cash: float = 100000.0,
    ) -> None:
        self._strategy_name = strategy_name
        self._symbol = Symbol(symbol)
        self._start = start
        self._end = end
        self._cash = cash
        self._param_space = _PARAM_SPACES.get(strategy_name, {})

    def tune(self, n_trials: int = 50) -> TuneResult:
        """执行参数搜索。

        Args:
            n_trials: 搜索次数（默认 50）。

        Returns:
            TuneResult 包含最优参数和对应指标。
        """
        if not self._param_space:
            raise ValueError(f"策略 {self._strategy_name} 无可调参数")

        optuna.logging.set_verbosity(optuna.logging.WARNING)

        study = optuna.create_study(direction="maximize")
        study.optimize(self._objective, n_trials=n_trials, show_progress_bar=False)

        best = study.best_trial
        params = self._format_params(best.params)

        trials = []
        for t in study.trials:
            tp = self._format_params(t.params)
            trials.append({"params": tp, "sharpe": t.value if t.value is not None else 0.0})

        # 用最优参数跑一次取完整指标
        final_result = self._run_with_params(params)

        return TuneResult(
            strategy_name=self._strategy_name,
            best_params=params,
            best_sharpe=best.value if best.value is not None else 0.0,
            best_return=final_result["total_return"],
            n_trials=n_trials,
            trials=trials,
        )

    def _objective(self, trial: optuna.Trial) -> float:
        """Optuna 目标函数：返回夏普比率。"""
        params: dict[str, int | float] = {}
        for name, (ptype, low, high, step) in self._param_space.items():
            if ptype == "int":
                params[name] = trial.suggest_int(name, int(low), int(high), step=int(step))  # type: ignore[arg-type]
            else:
                params[name] = trial.suggest_float(name, low, high, step=step)  # type: ignore[arg-type]

        result = self._run_with_params(params)
        return result["sharpe_ratio"]

    def _run_with_params(self, params: dict[str, int | float]) -> dict[str, float]:
        """用指定参数跑回测，返回关键指标。"""
        from qs.execution.runner import BacktestRunner
        from qs.market.feed import ParquetDataFeed
        from qs.market.types import Timeframe
        from qs.storage.parquet_store import ParquetStore
        from qs.storage.paths import StoragePath

        cls = get_strategy_class(self._strategy_name)
        strat = cls(**params)

        paths = StoragePath()
        store = ParquetStore()
        data_path = paths.raw_parquet(self._symbol, "day")
        feed = ParquetDataFeed(self._symbol, Timeframe.DAY, store, data_path)

        runner = (
            BacktestRunner(str(self._symbol), self._start, self._end)
            .strategy(strat)
            .cash(self._cash)
        )
        result = runner.run(feed)

        return {
            "sharpe_ratio": self._extract_sharpe(result),
            "total_return": self._extract_return(result),
        }

    def _extract_sharpe(self, result: object) -> float:
        """从 BacktestResult 提取夏普比率。"""
        from qs.backtest.types import BacktestResult
        from qs.execution.evaluator import BacktestEvaluator

        bt_result = result if isinstance(result, BacktestResult) else None
        if bt_result is None:
            return 0.0
        evaluator = BacktestEvaluator()
        report = evaluator.evaluate(bt_result)
        return report.sharpe_ratio

    def _extract_return(self, result: object) -> float:
        """从 BacktestResult 提取总收益率。"""
        from qs.backtest.types import BacktestResult
        from qs.execution.evaluator import BacktestEvaluator

        bt_result = result if isinstance(result, BacktestResult) else None
        if bt_result is None:
            return 0.0
        evaluator = BacktestEvaluator()
        report = evaluator.evaluate(bt_result)
        return report.total_return

    def _format_params(self, raw_params: dict[str, float]) -> dict[str, int | float]:
        """将 Optuna 参数格式化为策略构造函数接受的类型。"""
        result: dict[str, int | float] = {}
        for name, (ptype, _low, _high, _step) in self._param_space.items():
            if name in raw_params:
                result[name] = int(raw_params[name]) if ptype == "int" else float(raw_params[name])
        return result
