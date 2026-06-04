"""实验追踪——MLflow 封装。

提供轻量级的实验追踪接口，底层用 MLflow 的本地 SQLite 存储。
不依赖远程服务器，所有数据保存在本地 ./mlruns 目录。

依赖约束：仅依赖 qs.ml.types，不依赖策略/回测等业务模块。
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from qs.ml.types import TrainingResult

__all__ = ["ExperimentTracker"]


class ExperimentTracker:
    """MLflow 实验追踪封装。

    使用方式::

        tracker = ExperimentTracker("my_experiment")
        tracker.log_params({"model": "lightgbm", "lr": 0.05})
        tracker.log_metrics({"r2": 0.85})
        tracker.log_training_result(result)
        tracker.end_run()

    Args:
        experiment_name: 实验名称。
        tracking_uri:    MLflow tracking URI（默认本地 sqlite:///.mlruns/mlflow.db）。
    """

    def __init__(
        self,
        experiment_name: str = "default",
        tracking_uri: str = "sqlite:///.mlruns/mlflow.db",
    ) -> None:
        self._experiment_name = experiment_name
        self._tracking_uri = tracking_uri
        self._active = False
        # 允许旧版 file store（MLflow >=3.0 默认禁用）
        os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")

    def _ensure_mlflow(self) -> Any:
        """延迟导入 mlflow（避免未安装时 import 失败）。"""
        import mlflow

        mlflow.set_tracking_uri(self._tracking_uri)
        return mlflow

    def start_run(self, run_name: str | None = None) -> None:
        """开始一个新的 run。"""
        mlflow = self._ensure_mlflow()
        mlflow.set_experiment(self._experiment_name)
        mlflow.start_run(run_name=run_name)
        self._active = True

    def end_run(self) -> None:
        """结束当前 run。"""
        if not self._active:
            return
        import mlflow

        mlflow.end_run()
        self._active = False

    def log_params(self, params: dict[str, Any]) -> None:
        """记录参数。"""
        mlflow = self._ensure_mlflow()
        if not self._active:
            self.start_run()
        for k, v in params.items():
            mlflow.log_param(k, v)

    def log_metrics(self, metrics: dict[str, float]) -> None:
        """记录指标。"""
        mlflow = self._ensure_mlflow()
        if not self._active:
            self.start_run()
        mlflow.log_metrics(metrics)

    def log_training_result(self, result: TrainingResult) -> None:
        """记录训练结果（自动提取指标 + 特征重要性）。"""
        self.log_metrics(
            {
                "train_score": result.train_score,
                "val_score": result.val_score,
                "test_score": result.test_score,
                "n_train": float(result.n_train),
                "n_val": float(result.n_val),
                "n_test": float(result.n_test),
            }
        )
        self.log_params(
            {
                "model_type": result.model_type.value,
            }
        )
        if result.feature_importance:
            for feat, imp in result.feature_importance.items():
                self.log_metrics({f"importance_{feat}": imp})

    def log_artifact(self, path: Path) -> None:
        """记录文件产物（如模型、图表）。"""
        mlflow = self._ensure_mlflow()
        if not self._active:
            self.start_run()
        mlflow.log_artifact(str(path))

    @property
    def is_active(self) -> bool:
        return self._active
