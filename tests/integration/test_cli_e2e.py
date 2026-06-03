"""T8.2.1: E2E 测试 — CLI 完整流程。

用子进程调用 `qs run-backtest`，验证：
1. CLI 入口能正确解析参数并退出
2. run-backtest 使用 Parquet fixture 数据能产出 HTML + CSV 报告
3. 报告文件存在且非空
"""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

_SHANGHAI = ZoneInfo("Asia/Shanghai")


def _make_fixture_parquet(path: Path, n_bars: int = 60) -> None:
    """构造一个含涨跌交替的 Parquet fixture 文件。"""
    rows: list[dict[str, object]] = []
    base = datetime(2024, 1, 2, tzinfo=_SHANGHAI)
    patterns = [
        (10, 8.0, 12.0),  # 涨
        (10, 12.0, 8.0),  # 跌
        (10, 8.0, 12.0),  # 涨
        (10, 12.0, 8.0),  # 跌
        (10, 8.0, 12.0),  # 涨
        (10, 12.0, 8.0),  # 跌
    ]
    idx = 0
    for length, start, end in patterns:
        step = (end - start) / max(length - 1, 1)
        for i in range(length):
            price = round(start + i * step, 2)
            ts = base + timedelta(days=idx)
            rows.append(
                {
                    "date": ts.strftime("%Y-%m-%d"),
                    "open": price - 0.1,
                    "high": price + 0.2,
                    "low": price - 0.2,
                    "close": price,
                    "volume": 100000.0,
                    "adjust_factor": 1.0,
                }
            )
            idx += 1

    df = pd.DataFrame(rows[:n_bars])
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, engine="pyarrow", index=False)


def _run_cli(*args: str, cwd: str | None = None) -> subprocess.CompletedProcess[str]:
    """用子进程调用 qs CLI。"""
    return subprocess.run(
        [sys.executable, "-m", "qs", *args],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=cwd,
    )


class TestCLIHelp:
    """验证 CLI 入口基本可用。"""

    def test_help(self) -> None:
        result = _run_cli("--help")
        assert result.returncode == 0
        assert "download" in result.stdout
        assert "run-backtest" in result.stdout

    def test_run_backtest_help(self) -> None:
        result = _run_cli("run-backtest", "--help")
        assert result.returncode == 0
        assert "--symbol" in result.stdout

    def test_download_help(self) -> None:
        result = _run_cli("download", "--help")
        assert result.returncode == 0
        assert "--symbol" in result.stdout


class TestRunBacktestE2E:
    """E2E: run-backtest 子命令完整流程。"""

    @pytest.fixture()
    def fixture_data(self, tmp_path: Path) -> Path:
        """创建 fixture Parquet 文件并返回路径。"""
        # 放在 tmp_path/data/raw/ 下，符合 StoragePath 约定
        data_path = tmp_path / "data" / "raw" / "510300_day.parquet"
        _make_fixture_parquet(data_path, 60)
        return tmp_path

    def test_run_backtest_produces_reports(self, fixture_data: Path) -> None:
        """run-backtest 使用 fixture 数据产出报告。"""
        output_dir = fixture_data / "reports" / "test_run"
        result = _run_cli(
            "run-backtest",
            "--symbol",
            "510300",
            "--start",
            "2024-01-01",
            "--end",
            "2024-03-31",
            "--strategy",
            "ma_cross",
            "--fast",
            "3",
            "--slow",
            "7",
            "--output",
            str(output_dir),
            cwd=str(fixture_data),
        )

        # CLI 成功退出
        assert result.returncode == 0, f"stderr: {result.stderr}\nstdout: {result.stdout}"

        # 报告文件生成
        assert (output_dir / "trades.csv").exists()
        assert (output_dir / "equity.csv").exists()
        assert (output_dir / "report.html").exists()

        # trades.csv 非空（有 BOM 头 + 内容）
        trades_content = (output_dir / "trades.csv").read_text(encoding="utf-8-sig")
        assert len(trades_content) > 10

        # equity.csv 非空
        equity_content = (output_dir / "equity.csv").read_text(encoding="utf-8-sig")
        assert len(equity_content) > 10

        # HTML 非空
        html_content = (output_dir / "report.html").read_text()
        assert len(html_content) > 100

    def test_run_backtest_no_data_fails(self, tmp_path: Path) -> None:
        """没有数据时 run-backtest 报错退出。"""
        result = _run_cli(
            "run-backtest",
            "--symbol",
            "999999",
            "--start",
            "2024-01-01",
            "--end",
            "2024-03-31",
            cwd=str(tmp_path),
        )
        assert result.returncode != 0
