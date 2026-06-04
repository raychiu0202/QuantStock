"""T1.3.2: import-linter 配置验证测试。"""

from __future__ import annotations

import tomllib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PYPROJECT_TOML = PROJECT_ROOT / "pyproject.toml"


class TestImportLinterConfig:
    def test_pyproject_has_importlinter_section(self) -> None:
        with PYPROJECT_TOML.open("rb") as f:
            data = tomllib.load(f)
        assert "importlinter" in data.get("tool", {})

    def test_root_package_is_qs(self) -> None:
        with PYPROJECT_TOML.open("rb") as f:
            data = tomllib.load(f)
        assert data["tool"]["importlinter"]["root_package"] == "qs"

    def test_has_contracts(self) -> None:
        with PYPROJECT_TOML.open("rb") as f:
            data = tomllib.load(f)
        contracts = data["tool"]["importlinter"]["contracts"]
        assert len(contracts) >= 8  # 8 forbidden contracts

    def test_commons_contract_forbids_business_modules(self) -> None:
        with PYPROJECT_TOML.open("rb") as f:
            data = tomllib.load(f)
        commons_contract = next(
            c for c in data["tool"]["importlinter"]["contracts"] if "commons" in c["name"]
        )
        forbidden = set(commons_contract["forbidden_modules"])
        expected = {
            "qs.market",
            "qs.storage",
            "qs.strategy",
            "qs.portfolio",
            "qs.broker",
            "qs.risk",
            "qs.backtest",
            "qs.reporting",
            "qs.execution",
            "qs.factor",
            "qs.ml",
        }
        assert expected == forbidden
