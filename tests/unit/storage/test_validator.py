"""T2.2.3: DataValidator 单元测试。"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from qs.storage.validator import DataValidator, ValidationIssue, ValidationResult


@pytest.fixture()
def validator() -> DataValidator:
    return DataValidator()


def _valid_df() -> pd.DataFrame:
    """连续 5 个交易日的合法 DataFrame。"""
    return pd.DataFrame(
        {
            "date": pd.to_datetime(
                ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-01-08"]
            ),
            "open": [10.0, 10.5, 10.2, 10.8, 11.0],
            "high": [10.5, 10.8, 10.6, 11.0, 11.2],
            "low": [9.8, 10.2, 10.0, 10.5, 10.8],
            "close": [10.2, 10.6, 10.4, 10.9, 11.0],
            "volume": [100000, 120000, 80000, 150000, 90000],
        }
    )


class TestValidationResult:
    def test_valid_result(self) -> None:
        r = ValidationResult(is_valid=True, issues=())
        assert r.is_valid
        assert len(r.issues) == 0

    def test_invalid_result(self) -> None:
        issue = ValidationIssue(rule="R2", message="有空值", rows=(0, 3))
        r = ValidationResult(is_valid=False, issues=(issue,))
        assert not r.is_valid
        assert len(r.issues) == 1
        assert r.issues[0].rule == "R2"

    def test_frozen(self) -> None:
        r = ValidationResult(is_valid=True, issues=())
        with pytest.raises(AttributeError):
            r.is_valid = False  # type: ignore[misc]

    def test_issue_frozen(self) -> None:
        issue = ValidationIssue(rule="R3", message="high < low", rows=(1,))
        with pytest.raises(AttributeError):
            issue.rule = "R1"  # type: ignore[misc]


class TestValidData:
    def test_valid_df_passes(self, validator: DataValidator) -> None:
        """TS-1: 合法 DataFrame 校验通过。"""
        result = validator.validate(_valid_df())
        assert result.is_valid
        assert len(result.issues) == 0


class TestMissingColumns:
    def test_missing_required_column(self, validator: DataValidator) -> None:
        """TS-2: 缺少必需列 → 报告。"""
        df = pd.DataFrame({"date": [], "close": []})
        result = validator.validate(df)
        assert not result.is_valid
        rules = [i.rule for i in result.issues]
        assert "missing_columns" in rules


class TestNulls:
    def test_nan_in_price(self, validator: DataValidator) -> None:
        """TS-3: NaN 空值 → 报告 R2。"""
        df = _valid_df().copy()
        df.loc[1, "close"] = np.nan
        result = validator.validate(df)
        assert not result.is_valid
        null_issues = [i for i in result.issues if i.rule == "null_values"]
        assert len(null_issues) > 0

    def test_nan_in_volume(self, validator: DataValidator) -> None:
        df = _valid_df().copy()
        df.loc[2, "volume"] = np.nan
        result = validator.validate(df)
        assert not result.is_valid
        null_issues = [i for i in result.issues if i.rule == "null_values"]
        assert len(null_issues) > 0


class TestPriceConsistency:
    def test_high_less_than_low(self, validator: DataValidator) -> None:
        """TS-4: high < low → 报告 R3。"""
        df = _valid_df().copy()
        df.loc[0, "high"] = 9.0
        df.loc[0, "low"] = 10.0
        result = validator.validate(df)
        assert not result.is_valid
        price_issues = [i for i in result.issues if i.rule == "price_consistency"]
        assert len(price_issues) > 0

    def test_open_out_of_range(self, validator: DataValidator) -> None:
        """open 超出 [low, high] → 报告。"""
        df = _valid_df().copy()
        df.loc[0, "open"] = 15.0  # 远超 high
        result = validator.validate(df)
        assert not result.is_valid
        price_issues = [i for i in result.issues if i.rule == "price_consistency"]
        assert len(price_issues) > 0

    def test_close_out_of_range(self, validator: DataValidator) -> None:
        """close 超出 [low, high] → 报告。"""
        df = _valid_df().copy()
        df.loc[2, "close"] = 5.0  # 低于 low
        result = validator.validate(df)
        assert not result.is_valid
        price_issues = [i for i in result.issues if i.rule == "price_consistency"]
        assert len(price_issues) > 0


class TestNonNegative:
    def test_negative_price(self, validator: DataValidator) -> None:
        """TS-5: 负数价格 → 报告 R4。"""
        df = _valid_df().copy()
        df.loc[0, "close"] = -1.0
        result = validator.validate(df)
        assert not result.is_valid
        neg_issues = [i for i in result.issues if i.rule == "non_negative"]
        assert len(neg_issues) > 0

    def test_negative_volume(self, validator: DataValidator) -> None:
        df = _valid_df().copy()
        df.loc[3, "volume"] = -100
        result = validator.validate(df)
        assert not result.is_valid
        neg_issues = [i for i in result.issues if i.rule == "non_negative"]
        assert len(neg_issues) > 0

    def test_zero_values_are_ok(self, validator: DataValidator) -> None:
        """价格为 0 是合法的（停牌）。"""
        df = _valid_df().copy()
        df.loc[0, "volume"] = 0
        result = validator.validate(df)
        neg_issues = [i for i in result.issues if i.rule == "non_negative"]
        assert len(neg_issues) == 0


class TestMissingDates:
    def test_gap_detected(self, validator: DataValidator) -> None:
        """TS-6: 缺失交易日 → 报告 R5。"""
        df = pd.DataFrame(
            {
                "date": pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-20"]),
                "open": [10.0, 10.5, 11.0],
                "high": [10.5, 10.8, 11.2],
                "low": [9.8, 10.2, 10.8],
                "close": [10.2, 10.6, 11.0],
                "volume": [100000, 120000, 90000],
            }
        )
        result = validator.validate(df)
        assert not result.is_valid
        date_issues = [i for i in result.issues if i.rule == "missing_dates"]
        assert len(date_issues) > 0

    def test_consecutive_days_ok(self, validator: DataValidator) -> None:
        """连续工作日不报缺日。"""
        df = pd.DataFrame(
            {
                "date": pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"]),
                "open": [10.0, 10.5, 10.2],
                "high": [10.5, 10.8, 10.6],
                "low": [9.8, 10.2, 10.0],
                "close": [10.2, 10.6, 10.4],
                "volume": [100000, 120000, 80000],
            }
        )
        result = validator.validate(df)
        date_issues = [i for i in result.issues if i.rule == "missing_dates"]
        assert len(date_issues) == 0

    def test_weekend_gap_ok(self, validator: DataValidator) -> None:
        """跨周末（周五→周一）不报缺日。"""
        df = pd.DataFrame(
            {
                "date": pd.to_datetime(["2024-01-05", "2024-01-08"]),
                "open": [10.0, 10.5],
                "high": [10.5, 10.8],
                "low": [9.8, 10.2],
                "close": [10.2, 10.6],
                "volume": [100000, 120000],
            }
        )
        result = validator.validate(df)
        date_issues = [i for i in result.issues if i.rule == "missing_dates"]
        assert len(date_issues) == 0


class TestEmptyDataFrame:
    def test_empty_df_passes(self, validator: DataValidator) -> None:
        """TS-7: 空 DataFrame 校验通过。"""
        df = pd.DataFrame(
            {
                "date": pd.Series(dtype="datetime64[ns]"),
                "open": pd.Series(dtype="float64"),
                "high": pd.Series(dtype="float64"),
                "low": pd.Series(dtype="float64"),
                "close": pd.Series(dtype="float64"),
                "volume": pd.Series(dtype="float64"),
            }
        )
        result = validator.validate(df)
        assert result.is_valid


class TestMultipleIssues:
    def test_returns_all_issues(self, validator: DataValidator) -> None:
        """TS-8: 多问题同时返回。"""
        df = _valid_df().copy()
        df.loc[0, "close"] = np.nan  # null
        df.loc[1, "high"] = 5.0  # high < low
        df.loc[2, "volume"] = -10  # negative
        result = validator.validate(df)
        assert not result.is_valid
        assert len(result.issues) >= 3


class TestModuleDependencies:
    def test_no_business_module_imports(self) -> None:
        """TS-9: 不依赖业务模块。"""
        mod = sys.modules.get("qs.storage.validator")
        assert mod is not None
        source = Path(mod.__file__).read_text(encoding="utf-8")
        forbidden = (
            "qs.market",
            "qs.strategy",
            "qs.portfolio",
            "qs.broker",
            "qs.risk",
            "qs.backtest",
            "qs.reporting",
            "qs.execution",
        )
        for prefix in forbidden:
            assert f"import {prefix}" not in source
            assert f"from {prefix}" not in source
