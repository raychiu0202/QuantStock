"""qs/backtest/validator.py 单元测试。"""

from __future__ import annotations

import warnings
from datetime import date, datetime
from zoneinfo import ZoneInfo

from qs.backtest.types import BacktestConfig, BacktestResult
from qs.backtest.validator import validate_backtest
from qs.commons.types import Symbol
from qs.portfolio.portfolio import Portfolio
from qs.portfolio.trade import Trade

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_SYMBOL = Symbol("510300")


def _make_result(
    initial: float = 100000.0,
    n_bars: int = 20,
    trades: list[Trade] | None = None,
    bars_processed: int = 20,
) -> BacktestResult:
    """构造用于测试的 BacktestResult。"""
    config = BacktestConfig(
        symbol=_SYMBOL,
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 31),
    )
    pf = Portfolio.create(initial_cash=initial)

    # 加交易
    if trades:
        for t in trades:
            pf.apply_trade(t)

    # 拍快照
    for day in range(1, n_bars + 1):
        price = 10.0 + day * 0.1
        pf.update_market_price(_SYMBOL, price)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            pf.snapshot(datetime(2024, 1, day + 1, tzinfo=_SHANGHAI))

    return BacktestResult(config=config, portfolio=pf, bars_processed=bars_processed)


def _codes(result: BacktestResult, **kwargs: object) -> list[str]:
    """提取 warning codes。"""
    diag = validate_backtest(result, **kwargs)  # type: ignore[arg-type]
    return [w.code for w in diag]


class TestHardConstraints:
    def test_no_warnings_when_healthy(self) -> None:
        """正常结果无警告。"""
        codes = _codes(_make_result())
        assert "H1" not in codes
        assert "H2" not in codes
        assert "H3" not in codes

    def test_h1_negative_cash(self) -> None:
        """H1: 现金为负（通过 apply_trade 超支）。"""
        # 买入超过现金的股票
        trades = [
            Trade(
                order_id=1,
                timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
                symbol=_SYMBOL,
                side="buy",
                price=2000.0,
                quantity=100,
                commission=10.0,
                stamp_duty=0.0,
            ),
        ]
        # initial=100000, buy cost=200000, cash will be negative
        result = _make_result(initial=100000.0, trades=trades)
        # 检查确实现金为负
        min_cash = min(s.cash for s in result.portfolio.equity_curve)
        if min_cash >= 0:
            # 如果超支被阻止了，直接跳过
            import pytest

            pytest.skip("Portfolio prevents negative cash — H1 enforced upstream")
        codes = _codes(result)
        assert "H1" in codes

    def test_h4_zero_price(self) -> None:
        """H4: 成交价为 0。"""
        trades = [
            Trade(
                order_id=1,
                timestamp=datetime(2024, 1, 2, tzinfo=_SHANGHAI),
                symbol=_SYMBOL,
                side="buy",
                price=0.0,
                quantity=100,
                commission=0.0,
                stamp_duty=0.0,
            ),
        ]
        codes = _codes(_make_result(trades=trades))
        assert "H4" in codes


class TestSoftDiagnostics:
    def test_s1_zero_win_rate(self) -> None:
        """S1: 胜率 0%。"""
        # 买入后亏钱卖出
        trades = [
            Trade(1, datetime(2024, 1, 2, tzinfo=_SHANGHAI), _SYMBOL, "buy", 10.0, 100, 3.0, 0.0),
            Trade(2, datetime(2024, 1, 3, tzinfo=_SHANGHAI), _SYMBOL, "sell", 9.0, 100, 3.0, 0.5),
            Trade(3, datetime(2024, 1, 4, tzinfo=_SHANGHAI), _SYMBOL, "buy", 9.5, 100, 3.0, 0.0),
            Trade(4, datetime(2024, 1, 5, tzinfo=_SHANGHAI), _SYMBOL, "sell", 8.5, 100, 3.0, 0.5),
        ]
        codes = _codes(_make_result(trades=trades))
        assert "S1" in codes

    def test_s2_zero_profit_factor(self) -> None:
        """S2: 盈亏比 0。"""
        trades = [
            Trade(1, datetime(2024, 1, 2, tzinfo=_SHANGHAI), _SYMBOL, "buy", 10.0, 100, 3.0, 0.0),
            Trade(2, datetime(2024, 1, 3, tzinfo=_SHANGHAI), _SYMBOL, "sell", 9.0, 100, 3.0, 0.5),
        ]
        codes = _codes(_make_result(trades=trades))
        assert "S2" in codes

    def test_s3_too_few_trades(self) -> None:
        """S3: 交易太少。"""
        trades = [
            Trade(1, datetime(2024, 1, 2, tzinfo=_SHANGHAI), _SYMBOL, "buy", 10.0, 100, 3.0, 0.0),
            Trade(2, datetime(2024, 1, 3, tzinfo=_SHANGHAI), _SYMBOL, "sell", 11.0, 100, 3.0, 0.5),
        ]
        codes = _codes(_make_result(trades=trades))
        assert "S3" in codes

    def test_no_warnings_when_strategy_works(self) -> None:
        """策略正常时无 soft warnings。"""
        # 买入后赚钱卖出
        trades = [
            Trade(1, datetime(2024, 1, 2, tzinfo=_SHANGHAI), _SYMBOL, "buy", 10.0, 100, 3.0, 0.0),
            Trade(2, datetime(2024, 1, 3, tzinfo=_SHANGHAI), _SYMBOL, "sell", 11.0, 100, 3.0, 0.5),
            Trade(3, datetime(2024, 1, 4, tzinfo=_SHANGHAI), _SYMBOL, "buy", 10.5, 100, 3.0, 0.0),
            Trade(4, datetime(2024, 1, 5, tzinfo=_SHANGHAI), _SYMBOL, "sell", 9.5, 100, 3.0, 0.5),
            Trade(5, datetime(2024, 1, 6, tzinfo=_SHANGHAI), _SYMBOL, "buy", 10.0, 100, 3.0, 0.0),
            Trade(6, datetime(2024, 1, 7, tzinfo=_SHANGHAI), _SYMBOL, "sell", 12.0, 100, 3.0, 0.5),
        ]
        codes = _codes(_make_result(trades=trades))
        # 有赚有亏，3 笔交易以上，不应触发 S1/S2/S3
        assert "S1" not in codes
        assert "S2" not in codes
        assert "S3" not in codes


class TestStrategyValue:
    def test_v1_underperforms_benchmark(self) -> None:
        """V1: 策略跑输买入持有。"""
        trades = [
            Trade(1, datetime(2024, 1, 2, tzinfo=_SHANGHAI), _SYMBOL, "buy", 10.0, 100, 3.0, 0.0),
            Trade(2, datetime(2024, 1, 3, tzinfo=_SHANGHAI), _SYMBOL, "sell", 11.0, 100, 3.0, 0.5),
            Trade(3, datetime(2024, 1, 4, tzinfo=_SHANGHAI), _SYMBOL, "buy", 10.5, 100, 3.0, 0.0),
            Trade(4, datetime(2024, 1, 5, tzinfo=_SHANGHAI), _SYMBOL, "sell", 9.5, 100, 3.0, 0.5),
            Trade(5, datetime(2024, 1, 6, tzinfo=_SHANGHAI), _SYMBOL, "buy", 10.0, 100, 3.0, 0.0),
            Trade(6, datetime(2024, 1, 7, tzinfo=_SHANGHAI), _SYMBOL, "sell", 12.0, 100, 3.0, 0.5),
        ]
        # 基准涨了 50%，策略只涨了一点 → 跑输
        codes = _codes(_make_result(trades=trades), benchmark_return=0.50)
        assert "V1" in codes

    def test_v1_not_triggered_when_beating_benchmark(self) -> None:
        """V1: 策略跑赢基准时不触发。"""
        trades = [
            Trade(1, datetime(2024, 1, 2, tzinfo=_SHANGHAI), _SYMBOL, "buy", 10.0, 100, 3.0, 0.0),
            Trade(2, datetime(2024, 1, 3, tzinfo=_SHANGHAI), _SYMBOL, "sell", 11.0, 100, 3.0, 0.5),
            Trade(3, datetime(2024, 1, 4, tzinfo=_SHANGHAI), _SYMBOL, "buy", 10.5, 100, 3.0, 0.0),
            Trade(4, datetime(2024, 1, 5, tzinfo=_SHANGHAI), _SYMBOL, "sell", 9.5, 100, 3.0, 0.5),
            Trade(5, datetime(2024, 1, 6, tzinfo=_SHANGHAI), _SYMBOL, "buy", 10.0, 100, 3.0, 0.0),
            Trade(6, datetime(2024, 1, 7, tzinfo=_SHANGHAI), _SYMBOL, "sell", 12.0, 100, 3.0, 0.5),
        ]
        codes = _codes(_make_result(trades=trades), benchmark_return=-0.10)
        assert "V1" not in codes

    def test_v3_cost_sensitivity(self) -> None:
        """V3: 佣金翻倍后策略亏损。"""
        config = BacktestConfig(
            symbol=_SYMBOL,
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 31),
        )
        pf = Portfolio.create(initial_cash=100000.0)
        # 3 轮买卖: buy@10 sell@14.5, 每轮毛利润 450, 佣金 402
        # 总毛利润 1350, 总佣金 1206, 净利润 144 > 0
        # 佣金翻倍后: 144 - 1206 = -1062 < 0 → 触发 V3
        for i in range(3):
            pf.apply_trade(
                Trade(
                    i * 2 + 1,
                    datetime(2024, 1, i * 2 + 2, tzinfo=_SHANGHAI),
                    _SYMBOL,
                    "buy",
                    10.0,
                    100,
                    200.0,
                    0.0,
                )
            )
            pf.apply_trade(
                Trade(
                    i * 2 + 2,
                    datetime(2024, 1, i * 2 + 3, tzinfo=_SHANGHAI),
                    _SYMBOL,
                    "sell",
                    14.5,
                    100,
                    200.0,
                    2.0,
                )
            )
        for day in range(1, 21):
            pf.update_market_price(_SYMBOL, 14.5)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                pf.snapshot(datetime(2024, 1, day + 1, tzinfo=_SHANGHAI))

        result = BacktestResult(config=config, portfolio=pf, bars_processed=20)
        codes = _codes(result)
        assert "V3" in codes
