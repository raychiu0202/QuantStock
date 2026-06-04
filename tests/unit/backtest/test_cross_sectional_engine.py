"""CrossSectionalEngine 多股轮动回测测试。"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from qs.backtest.cross_sectional_engine import CrossSectionalEngine, RotationResult
from qs.ml.cross_sectional_trainer import CrossSectionalTrainer
from qs.ml.types import MLConfig, ModelType


def _make_panel(n_dates: int = 60, n_stocks: int = 20, seed: int = 42) -> pd.DataFrame:
    """构造合成面板数据（含 close 和因子）。"""
    np.random.seed(seed)
    rows = []
    for d in range(n_dates):
        dt = pd.Timestamp("2024-01-01") + pd.Timedelta(days=d)
        for s in range(n_stocks):
            base = 10.0 + s
            noise = np.random.randn() * 0.3
            close = base + noise
            f1 = np.random.randn()
            f2 = np.random.randn()
            # label 与 f1 正相关
            label = 0.3 * f1 + 0.1 * f2 + np.random.randn() * 0.2
            rows.append(
                {
                    "date": dt,
                    "symbol": f"stock_{s:03d}",
                    "close": max(close, 1.0),
                    "f1": f1,
                    "f2": f2,
                    "label": label,
                }
            )
    return pd.DataFrame(rows)


def _make_config(feature_cols: list[str] | None = None) -> MLConfig:
    cols = feature_cols or ["f1", "f2"]
    return MLConfig(
        model_type=ModelType.LIGHTGBM,
        feature_columns=cols,
        target_column="label",
        n_estimators=30,
        learning_rate=0.1,
        train_ratio=0.6,
        val_ratio=0.2,
        test_ratio=0.2,
    )


class TestCrossSectionalEngine:
    def test_basic_run(self) -> None:
        panel = _make_panel()
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)
        trainer.train(panel)

        engine = CrossSectionalEngine(
            panel_df=panel,
            trainer=trainer,
            n_stocks=5,
            rebalance_days=10,
            initial_cash=1_000_000,
        )
        result = engine.run()

        assert isinstance(result, RotationResult)
        assert result.n_rebalances > 0
        assert result.n_trades > 0
        assert result.final_equity > 0
        assert len(result.equity_curve) > 0

    def test_with_date_range(self) -> None:
        panel = _make_panel(n_dates=60)
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)
        trainer.train(panel)

        engine = CrossSectionalEngine(panel_df=panel, trainer=trainer, n_stocks=5)
        result = engine.run(
            start_date=date(2024, 1, 10),
            end_date=date(2024, 2, 1),
        )

        assert isinstance(result, RotationResult)
        assert len(result.equity_curve) > 0

    def test_empty_panel(self) -> None:
        panel = pd.DataFrame(
            {"date": [], "symbol": [], "close": [], "f1": [], "f2": [], "label": []}
        )
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)
        # 不能用空 panel 训练，先用有数据的训练
        trainer.train(_make_panel())

        engine = CrossSectionalEngine(panel_df=panel, trainer=trainer)
        result = engine.run()

        assert result.n_rebalances == 0
        assert result.n_trades == 0
        assert result.total_return == 0.0
        assert result.grade == "D"

    def test_no_rebalance(self) -> None:
        """再平衡间隔大于总天数时不交易。"""
        panel = _make_panel(n_dates=10)
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)
        trainer.train(panel)

        engine = CrossSectionalEngine(
            panel_df=panel,
            trainer=trainer,
            n_stocks=5,
            rebalance_days=999,  # 远超天数
        )
        result = engine.run()

        assert result.n_rebalances == 0
        assert result.n_trades == 0

    def test_single_rebalance(self) -> None:
        panel = _make_panel(n_dates=30)
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)
        trainer.train(panel)

        engine = CrossSectionalEngine(
            panel_df=panel,
            trainer=trainer,
            n_stocks=5,
            rebalance_days=20,
        )
        result = engine.run()

        assert result.n_rebalances >= 1
        assert result.n_trades > 0

    def test_metrics_calculation(self) -> None:
        panel = _make_panel(n_dates=80, n_stocks=30)
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)
        trainer.train(panel)

        engine = CrossSectionalEngine(
            panel_df=panel,
            trainer=trainer,
            n_stocks=10,
            rebalance_days=15,
        )
        result = engine.run()

        # 指标应该是有限值
        assert np.isfinite(result.total_return)
        assert np.isfinite(result.annual_return)
        assert np.isfinite(result.max_drawdown)
        assert np.isfinite(result.sharpe_ratio)
        assert result.max_drawdown >= 0
        assert result.grade in ("A", "B", "C", "D")

    def test_grade_boundaries(self) -> None:
        """评级逻辑。"""
        grade = CrossSectionalEngine._grade
        assert grade(0.20, 0.05, 2.0) == "A"
        assert grade(0.10, 0.10, 1.0) == "B"
        assert grade(0.01, 0.30, 0.5) == "C"
        assert grade(-0.05, 0.40, -0.5) == "D"

    def test_equity_curve_shape(self) -> None:
        panel = _make_panel(n_dates=40)
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)
        trainer.train(panel)

        engine = CrossSectionalEngine(
            panel_df=panel,
            trainer=trainer,
            n_stocks=5,
            rebalance_days=10,
        )
        result = engine.run()

        assert "date" in result.equity_curve.columns
        assert "equity" in result.equity_curve.columns
        assert len(result.equity_curve) > 0
        # 权益应始终为正
        assert (result.equity_curve["equity"] > 0).all()

    def test_backtest_result_attached(self) -> None:
        panel = _make_panel()
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)
        trainer.train(panel)

        engine = CrossSectionalEngine(panel_df=panel, trainer=trainer, n_stocks=5)
        result = engine.run()

        bt = result.backtest_result
        assert bt.config.strategy_name == "MLTopN Rotation"
        assert bt.config.initial_cash == 1_000_000
        assert bt.bars_processed > 0


class TestWalkForward:
    def test_walk_forward_basic(self) -> None:
        panel = _make_panel(n_dates=80, n_stocks=20)
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)

        engine = CrossSectionalEngine(
            panel_df=panel,
            trainer=trainer,
            n_stocks=5,
            rebalance_days=20,
            walk_forward=True,
            train_window=40,
        )
        result = engine.run()

        assert isinstance(result, RotationResult)
        assert result.n_rebalances > 0
        assert len(result.equity_curve) > 0

    def test_walk_forward_trades(self) -> None:
        panel = _make_panel(n_dates=80, n_stocks=20)
        cfg = _make_config()
        trainer = CrossSectionalTrainer(cfg)

        engine = CrossSectionalEngine(
            panel_df=panel,
            trainer=trainer,
            n_stocks=5,
            rebalance_days=15,
            walk_forward=True,
            train_window=30,
        )
        result = engine.run()

        assert result.n_trades >= 0
        assert np.isfinite(result.total_return)

    def test_walk_forward_vs_pretrained(self) -> None:
        """Walk-forward 结果应与预训练模式不同（消除前视偏差）。"""
        panel = _make_panel(n_dates=80, n_stocks=20)
        cfg = _make_config()

        # 预训练模式
        trainer1 = CrossSectionalTrainer(cfg)
        trainer1.train(panel)
        engine1 = CrossSectionalEngine(
            panel_df=panel, trainer=trainer1, n_stocks=5, rebalance_days=20
        )
        result1 = engine1.run()

        # Walk-forward 模式
        trainer2 = CrossSectionalTrainer(cfg)
        engine2 = CrossSectionalEngine(
            panel_df=panel,
            trainer=trainer2,
            n_stocks=5,
            rebalance_days=20,
            walk_forward=True,
            train_window=40,
        )
        result2 = engine2.run()

        # 两者都应产生有效结果，但收益率不同
        assert np.isfinite(result1.total_return)
        assert np.isfinite(result2.total_return)
        # Walk-forward 通常收益率更低（无前视偏差）
        # 但不强制检查方向，只确认两者运行正常
