"""T2.2.3: DataFrame 数据完整性校验。

DataValidator 是通用 DataFrame 校验工具——对 K 线数据做完整性检查，
不感知 MarketData 领域对象。

依赖约束（architecture §5）：
    本模块仅依赖 qs.commons + pandas，不依赖其他业务模块。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

import pandas as pd

__all__ = ["DataValidator", "ValidationIssue", "ValidationResult"]

_GAP_THRESHOLD_DAYS = 15


@dataclass(frozen=True)
class ValidationIssue:
    """单条校验问题。"""

    rule: str
    message: str
    rows: tuple[int, ...] | None = None


@dataclass(frozen=True)
class ValidationResult:
    """校验结果。"""

    is_valid: bool
    issues: tuple[ValidationIssue, ...]


class DataValidator:
    """K 线 DataFrame 完整性校验。

    使用方式::

        v = DataValidator()
        result = v.validate(df)
        if not result.is_valid:
            for issue in result.issues:
                print(f"[{issue.rule}] {issue.message}")
    """

    REQUIRED_COLUMNS: ClassVar[tuple[str, ...]] = (
        "date",
        "open",
        "high",
        "low",
        "close",
        "volume",
    )

    _PRICE_COLS: ClassVar[tuple[str, ...]] = ("open", "high", "low", "close")
    _NUMERIC_COLS: ClassVar[tuple[str, ...]] = ("open", "high", "low", "close", "volume")

    def validate(self, df: pd.DataFrame) -> ValidationResult:
        """执行全部校验规则。

        Args:
            df: 待校验的 DataFrame（期望含 date/open/high/low/close/volume 列）。

        Returns:
            ValidationResult 包含是否通过与所有问题列表。
        """
        issues: list[ValidationIssue] = []

        # R1: 必需列
        missing = [c for c in self.REQUIRED_COLUMNS if c not in df.columns]
        if missing:
            issues.append(
                ValidationIssue(
                    rule="missing_columns",
                    message=f"缺少必需列：{', '.join(missing)}",
                )
            )
            # 缺列时无法继续其他检查
            return ValidationResult(is_valid=False, issues=tuple(issues))

        # 空 DataFrame 直接通过
        if len(df) == 0:
            return ValidationResult(is_valid=True, issues=())

        # R2: 空值
        issues.extend(self._check_nulls(df))

        # R3: 价格一致性
        issues.extend(self._check_price_consistency(df))

        # R4: 非负
        issues.extend(self._check_non_negative(df))

        # R5: 缺失交易日
        issues.extend(self._check_missing_dates(df))

        is_valid = len(issues) == 0
        return ValidationResult(is_valid=is_valid, issues=tuple(issues))

    def _check_nulls(self, df: pd.DataFrame) -> list[ValidationIssue]:
        """R2: 检测空值。"""
        issues: list[ValidationIssue] = []
        for col in self._NUMERIC_COLS:
            null_mask = df[col].isna()
            if null_mask.any():
                rows = tuple(int(i) for i in null_mask[null_mask].index)
                issues.append(
                    ValidationIssue(
                        rule="null_values",
                        message=f"列 '{col}' 包含 {len(rows)} 个空值",
                        rows=rows,
                    )
                )
        return issues

    def _check_price_consistency(self, df: pd.DataFrame) -> list[ValidationIssue]:
        """R3: 价格一致性（high >= low, open/close 在 [low, high] 区间内）。"""
        issues: list[ValidationIssue] = []

        # high < low
        bad_hl = df["high"] < df["low"]
        if bad_hl.any():
            rows = tuple(int(i) for i in bad_hl[bad_hl].index)
            issues.append(
                ValidationIssue(
                    rule="price_consistency",
                    message=f"high < low 共 {len(rows)} 行",
                    rows=rows,
                )
            )

        # open 超出 [low, high]
        bad_open = (df["open"] < df["low"]) | (df["open"] > df["high"])
        if bad_open.any():
            rows = tuple(int(i) for i in bad_open[bad_open].index)
            issues.append(
                ValidationIssue(
                    rule="price_consistency",
                    message=f"open 超出 [low, high] 区间共 {len(rows)} 行",
                    rows=rows,
                )
            )

        # close 超出 [low, high]
        bad_close = (df["close"] < df["low"]) | (df["close"] > df["high"])
        if bad_close.any():
            rows = tuple(int(i) for i in bad_close[bad_close].index)
            issues.append(
                ValidationIssue(
                    rule="price_consistency",
                    message=f"close 超出 [low, high] 区间共 {len(rows)} 行",
                    rows=rows,
                )
            )

        return issues

    def _check_non_negative(self, df: pd.DataFrame) -> list[ValidationIssue]:
        """R4: 非负检查。"""
        issues: list[ValidationIssue] = []
        for col in self._NUMERIC_COLS:
            neg_mask = df[col] < 0
            if neg_mask.any():
                rows = tuple(int(i) for i in neg_mask[neg_mask].index)
                issues.append(
                    ValidationIssue(
                        rule="non_negative",
                        message=f"列 '{col}' 含 {len(rows)} 个负值",
                        rows=rows,
                    )
                )
        return issues

    def _check_missing_dates(self, df: pd.DataFrame) -> list[ValidationIssue]:
        """R5: 缺失交易日（间隔 > GAP_THRESHOLD_DAYS）。"""
        dates = pd.to_datetime(df["date"]).sort_values().reset_index(drop=True)
        if len(dates) < 2:
            return []

        gaps: list[int] = []
        for i in range(1, len(dates)):
            delta = (dates.iloc[i] - dates.iloc[i - 1]).days
            if delta > _GAP_THRESHOLD_DAYS:
                gaps.append(i)

        if not gaps:
            return []

        return [
            ValidationIssue(
                rule="missing_dates",
                message=f"发现 {len(gaps)} 处日期间隔 > {_GAP_THRESHOLD_DAYS} 天",
                rows=tuple(gaps),
            )
        ]
