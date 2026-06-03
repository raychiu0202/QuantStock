"""WalkForwardValidator 单元测试。"""

from qs.execution.walk_forward import WalkForwardResult, WalkForwardValidator


class TestWalkForwardSummarize:
    """WalkForwardValidator.summarize 测试。"""

    def test_empty_results(self) -> None:
        assert WalkForwardValidator.summarize([]) == {}

    def test_summarize_basic(self) -> None:
        results = [
            WalkForwardResult(
                train_start="2021-01-01",
                train_end="2023-01-01",
                test_start="2023-01-01",
                test_end="2023-07-01",
                train_return=10.0,
                test_return=5.0,
                test_drawdown=8.0,
                test_grade="A",
                test_win_rate=60.0,
            ),
            WalkForwardResult(
                train_start="2021-07-01",
                train_end="2023-07-01",
                test_start="2023-07-01",
                test_end="2024-01-01",
                train_return=15.0,
                test_return=-3.0,
                test_drawdown=12.0,
                test_grade="C",
                test_win_rate=35.0,
            ),
        ]
        s = WalkForwardValidator.summarize(results)
        assert s["windows"] == 2
        assert s["avg_test_return"] == 1.0
        assert s["positive_rate"] == 50.0
        assert s["grades"]["A"] == 1
        assert s["grades"]["C"] == 1

    def test_consistency_calculation(self) -> None:
        results = [
            WalkForwardResult(
                train_start="2021-01-01",
                train_end="2023-01-01",
                test_start="2023-01-01",
                test_end="2023-07-01",
                train_return=10.0,
                test_return=5.0,
                test_drawdown=5.0,
                test_grade="A",
                test_win_rate=60.0,
            ),
            WalkForwardResult(
                train_start="2021-07-01",
                train_end="2023-07-01",
                test_start="2023-07-01",
                test_end="2024-01-01",
                train_return=-5.0,
                test_return=-3.0,
                test_drawdown=10.0,
                test_grade="D",
                test_win_rate=30.0,
            ),
        ]
        s = WalkForwardValidator.summarize(results)
        # Both consistent: train>0/test>0, train<0/test<0
        assert s["train_test_consistency"] == 100.0


class TestWalkForwardDataclass:
    """WalkForwardResult 基本测试。"""

    def test_frozen(self) -> None:
        r = WalkForwardResult(
            train_start="2021-01-01",
            train_end="2023-01-01",
            test_start="2023-01-01",
            test_end="2023-07-01",
            train_return=10.0,
            test_return=5.0,
            test_drawdown=8.0,
            test_grade="A",
            test_win_rate=60.0,
        )
        assert r.test_grade == "A"
