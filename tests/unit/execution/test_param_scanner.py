"""ParamScanner 单元测试。"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from qs.execution.param_scanner import ParamCombo, ParamScanner


class TestParamCombo:
    def test_frozen_dataclass(self) -> None:
        """ParamCombo 是不可变 dataclass。"""
        combo = ParamCombo(
            params={"period": 10},
            avg_return=5.0,
            avg_drawdown=-10.0,
            avg_win_rate=60.0,
            hit_rate=75.0,
            total_trades=20,
        )
        assert combo.avg_return == 5.0
        with pytest.raises(AttributeError):
            combo.avg_return = 3.0  # type: ignore[misc]


class TestParamScannerBuilder:
    def test_param_grid_returns_self(self) -> None:
        """param_grid() 返回 self。"""
        scanner = ParamScanner(["600519"], "2024-01-01", "2024-12-31")
        result = scanner.param_grid(period=[10, 20])
        assert result is scanner

    def test_cash_returns_self(self) -> None:
        """cash() 返回 self。"""
        scanner = ParamScanner(["600519"], "2024-01-01", "2024-12-31")
        result = scanner.cash(200000)
        assert result is scanner


class TestRunValidation:
    def test_no_grid_raises(self) -> None:
        """未设置 param_grid 时 run() 抛 ValueError。"""
        scanner = ParamScanner(["600519"], "2024-01-01", "2024-12-31")
        with pytest.raises(ValueError, match="param_grid"):
            scanner.run()


class TestRunWithMockedData:
    @patch("qs.execution.param_scanner.StoragePath")
    @patch("qs.execution.param_scanner.ParquetStore")
    def test_empty_data_returns_empty_list(
        self,
        mock_store_cls: MagicMock,
        mock_paths_cls: MagicMock,
    ) -> None:
        """所有标的无数据时返回空列表。"""
        mock_path = MagicMock()
        mock_path.exists.return_value = False
        mock_paths_inst = MagicMock()
        mock_paths_inst.raw_parquet.return_value = mock_path
        mock_paths_cls.return_value = mock_paths_inst

        scanner = ParamScanner(["NOSYMBOL"], "2024-01-01", "2024-12-31").param_grid(period=[10, 20])

        results = scanner.run()
        assert results == []

    @patch("qs.execution.param_scanner._extract_metrics")
    @patch("qs.execution.param_scanner.BacktestRunner")
    @patch("qs.execution.param_scanner.ParquetDataFeed")
    @patch("qs.execution.param_scanner.StoragePath")
    @patch("qs.execution.param_scanner.ParquetStore")
    def test_results_sorted_by_avg_return(
        self,
        mock_store_cls: MagicMock,
        mock_paths_cls: MagicMock,
        mock_feed_cls: MagicMock,
        mock_runner_cls: MagicMock,
        mock_extract: MagicMock,
    ) -> None:
        """结果按 avg_return 降序排列。"""
        mock_path = MagicMock()
        mock_path.exists.return_value = True
        mock_paths_inst = MagicMock()
        mock_paths_inst.raw_parquet.return_value = mock_path
        mock_paths_cls.return_value = mock_paths_inst

        # 模拟 feed 每次迭代都返回新数据
        class FakeFeed:
            def __iter__(self):
                return iter([MagicMock()])

        mock_feed_cls.return_value = FakeFeed()

        # 用 call count 区分两次参数组合的收益
        call_count = [0]
        metrics_list = [
            MagicMock(total_return=5.0, max_drawdown=-8.0, win_rate=60.0, num_trades=10),
            MagicMock(total_return=15.0, max_drawdown=-5.0, win_rate=70.0, num_trades=8),
        ]

        def fake_extract(result: MagicMock) -> MagicMock:
            idx = call_count[0]
            call_count[0] += 1
            return metrics_list[idx]

        mock_extract.side_effect = fake_extract

        mock_runner_inst = MagicMock()
        mock_result = MagicMock()
        mock_runner_inst.run.return_value = mock_result
        mock_runner_cls.return_value = mock_runner_inst

        scanner = ParamScanner(["600519"], "2024-01-01", "2024-12-31").param_grid(
            breakout_period=[10, 20]
        )

        results = scanner.run()

        assert len(results) == 2
        assert results[0].avg_return >= results[1].avg_return

    @patch("qs.execution.param_scanner._extract_metrics")
    @patch("qs.execution.param_scanner.BacktestRunner")
    @patch("qs.execution.param_scanner.ParquetDataFeed")
    @patch("qs.execution.param_scanner.StoragePath")
    @patch("qs.execution.param_scanner.ParquetStore")
    def test_exception_skipped(
        self,
        mock_store_cls: MagicMock,
        mock_paths_cls: MagicMock,
        mock_feed_cls: MagicMock,
        mock_runner_cls: MagicMock,
        mock_extract: MagicMock,
    ) -> None:
        """单个标的出现异常时跳过，不影响其他。"""
        mock_path = MagicMock()
        mock_path.exists.return_value = True
        mock_paths_inst = MagicMock()
        mock_paths_inst.raw_parquet.return_value = mock_path
        mock_paths_cls.return_value = mock_paths_inst

        # 第一次迭代正常，第二次抛异常
        call_count = [0]

        class FakeFeed:
            def __init__(self, *args, **kwargs):
                pass

            def __iter__(self):
                call_count[0] += 1
                if call_count[0] == 1:
                    return iter([MagicMock()])
                raise RuntimeError("数据错误")

        mock_feed_cls.side_effect = FakeFeed

        mock_metrics = MagicMock(total_return=5.0, max_drawdown=-8.0, win_rate=60.0, num_trades=10)
        mock_extract.return_value = mock_metrics

        mock_runner_inst = MagicMock()
        mock_runner_inst.run.return_value = MagicMock()
        mock_runner_cls.return_value = mock_runner_inst

        scanner = ParamScanner(["600519"], "2024-01-01", "2024-12-31").param_grid(
            breakout_period=[10]
        )

        # 不应抛异常
        results = scanner.run()
        assert isinstance(results, list)
