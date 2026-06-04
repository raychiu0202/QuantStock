"""CrossSectionalAnalyzer 截面因子分析测试。"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from qs.factor.analysis.cross_sectional import CrossSectionalAnalyzer, CrossSectionalResult


def _make_panel(n_dates: int = 50, n_stocks: int = 30, seed: int = 42) -> pd.DataFrame:
    """构造多股截面面板数据。

    因子 momentum 与 forward_return 有正相关关系。
    """
    np.random.seed(seed)
    rows = []
    for d in range(n_dates):
        date = pd.Timestamp("2024-01-01") + pd.Timedelta(days=d)
        for s in range(n_stocks):
            factor_val = np.random.randn()
            # forward_return 与因子正相关 + 噪声
            noise = np.random.randn() * 0.5
            ret = 0.1 * factor_val + noise
            rows.append(
                {
                    "date": date,
                    "symbol": f"stock_{s:03d}",
                    "momentum": factor_val,
                    "volatility": np.abs(np.random.randn()),
                    "forward_return": ret,
                }
            )
    return pd.DataFrame(rows)


class TestCrossSectionalResult:
    def test_properties(self) -> None:
        r = CrossSectionalResult(
            factor_name="momentum",
            ic_series=pd.Series([0.1, 0.2, -0.1, 0.15, 0.05]),
            n_periods=5,
            n_stocks=30,
        )
        assert r.ic_mean == pytest.approx(0.08)
        assert r.n_periods == 5
        assert r.grade in {"A", "B", "C", "D"}

    def test_empty_ic_series(self) -> None:
        r = CrossSectionalResult(
            factor_name="test",
            ic_series=pd.Series(dtype=float),
            n_periods=0,
            n_stocks=0,
        )
        assert r.ic_mean == 0.0
        assert r.ir == 0.0
        assert r.win_rate == 0.0
        assert r.grade == "D"

    def test_to_ic_series(self) -> None:
        r = CrossSectionalResult(
            factor_name="momentum",
            ic_series=pd.Series([0.1, 0.2]),
            n_periods=2,
            n_stocks=10,
        )
        ics = r.to_ic_series()
        assert ics.factor_name == "momentum"
        assert len(ics.ic_values) == 2

    def test_to_summary(self) -> None:
        r = CrossSectionalResult(
            factor_name="momentum",
            ic_series=pd.Series([0.1, 0.2]),
            n_periods=2,
            n_stocks=10,
        )
        s = r.to_summary()
        assert s.factor_name == "momentum"
        assert s.n_periods == 2


class TestCrossSectionalAnalyzer:
    def test_init_invalid_min_stocks(self) -> None:
        with pytest.raises(ValueError, match="min_stocks"):
            CrossSectionalAnalyzer(min_stocks=1)

    def test_analyze_with_signal(self) -> None:
        panel = _make_panel(n_dates=50, n_stocks=30, seed=42)
        analyzer = CrossSectionalAnalyzer(min_stocks=10)
        result = analyzer.analyze(panel, "momentum")

        assert result.factor_name == "momentum"
        assert result.n_periods > 0
        assert result.n_stocks > 0
        # 因子与收益有正相关，IC 均值应 > 0
        assert result.ic_mean > 0

    def test_analyze_no_signal(self) -> None:
        panel = _make_panel(n_dates=50, n_stocks=30, seed=42)
        analyzer = CrossSectionalAnalyzer(min_stocks=10)
        result = analyzer.analyze(panel, "volatility")

        # volatility 是纯随机的，IC 均值应接近 0
        assert abs(result.ic_mean) < 0.1

    def test_analyze_missing_column(self) -> None:
        df = pd.DataFrame({"date": [1], "symbol": ["a"]})
        analyzer = CrossSectionalAnalyzer()
        result = analyzer.analyze(df, "nonexistent")
        assert result.n_periods == 0

    def test_analyze_all(self) -> None:
        panel = _make_panel(n_dates=30, n_stocks=20)
        analyzer = CrossSectionalAnalyzer(min_stocks=10)
        results = analyzer.analyze_all(panel, ["momentum", "volatility"])

        assert len(results) == 2
        assert results[0].factor_name == "momentum"
        assert results[1].factor_name == "volatility"

    def test_analyze_min_stocks_filter(self) -> None:
        # 只有 5 只股票，min_stocks=10 会跳过所有截面
        panel = _make_panel(n_dates=10, n_stocks=5)
        analyzer = CrossSectionalAnalyzer(min_stocks=10)
        result = analyzer.analyze(panel, "momentum")
        assert result.n_periods == 0

    def test_quantile_returns(self) -> None:
        panel = _make_panel(n_dates=30, n_stocks=30)
        analyzer = CrossSectionalAnalyzer(min_stocks=10)
        qr = analyzer.quantile_returns(panel, "momentum", n_quantiles=5)

        assert not qr.empty
        assert "q1" in qr.columns
        assert "q5" in qr.columns
        assert "spread" in qr.columns

    def test_quantile_returns_empty(self) -> None:
        df = pd.DataFrame({"date": [], "symbol": [], "momentum": [], "forward_return": []})
        analyzer = CrossSectionalAnalyzer()
        qr = analyzer.quantile_returns(df, "momentum")
        assert qr.empty
