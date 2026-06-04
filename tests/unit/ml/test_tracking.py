"""ExperimentTracker 测试。"""

from __future__ import annotations

from pathlib import Path

from qs.ml.tracking import ExperimentTracker
from qs.ml.types import ModelType, TrainingResult


class TestExperimentTracker:
    def test_init(self) -> None:
        tracker = ExperimentTracker("test")
        assert tracker._experiment_name == "test"
        assert not tracker.is_active

    def test_start_and_end_run(self, tmp_path: Path) -> None:
        uri = f"sqlite:///{tmp_path}/mlflow.db"
        tracker = ExperimentTracker("test_run", tracking_uri=uri)
        tracker.start_run(run_name="test1")
        assert tracker.is_active
        tracker.end_run()
        assert not tracker.is_active

    def test_log_params(self, tmp_path: Path) -> None:
        uri = f"sqlite:///{tmp_path}/mlflow.db"
        tracker = ExperimentTracker("test_params", tracking_uri=uri)
        tracker.start_run()
        tracker.log_params({"lr": 0.05, "n_estimators": 100})
        tracker.end_run()

    def test_log_metrics(self, tmp_path: Path) -> None:
        uri = f"sqlite:///{tmp_path}/mlflow.db"
        tracker = ExperimentTracker("test_metrics", tracking_uri=uri)
        tracker.start_run()
        tracker.log_metrics({"r2": 0.85, "rmse": 0.12})
        tracker.end_run()

    def test_log_training_result(self, tmp_path: Path) -> None:
        uri = f"sqlite:///{tmp_path}/mlflow.db"
        tracker = ExperimentTracker("test_result", tracking_uri=uri)
        result = TrainingResult(
            model_type=ModelType.LIGHTGBM,
            train_score=0.9,
            val_score=0.8,
            test_score=0.7,
            n_train=100,
            n_val=20,
            n_test=20,
            feature_importance={"f1": 0.6, "f2": 0.4},
        )
        tracker.start_run()
        tracker.log_training_result(result)
        tracker.end_run()

    def test_log_artifact(self, tmp_path: Path) -> None:
        uri = f"sqlite:///{tmp_path}/mlflow.db"
        artifact = tmp_path / "test.txt"
        artifact.write_text("test artifact")

        tracker = ExperimentTracker("test_artifact", tracking_uri=uri)
        tracker.start_run()
        tracker.log_artifact(artifact)
        tracker.end_run()

    def test_auto_start_run(self, tmp_path: Path) -> None:
        uri = f"sqlite:///{tmp_path}/mlflow.db"
        tracker = ExperimentTracker("test_auto", tracking_uri=uri)
        tracker.log_params({"auto": True})
        assert tracker.is_active
        tracker.end_run()

    def test_end_run_without_start(self) -> None:
        tracker = ExperimentTracker("test_noop")
        tracker.end_run()  # 不应该报错
        assert not tracker.is_active
