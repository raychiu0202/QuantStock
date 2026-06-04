"""集成测试 — 多品种组合风控端到端验证。

验证 Sprint 2 的 PortfolioRiskManager + SectorClassifier
在真实多品种回测中的表现：
1. 总仓位上限生效：多品种共享资金池不超过限额
2. 单品种权重上限生效：单品种不超权重
3. 行业集中度限制生效：同行业股票受限
4. 完整回测流程跑通：3 品种 + PortfolioRiskManager → 合理结果
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from qs.backtest.engine import BacktestEngine
from qs.backtest.types import BacktestConfig
from qs.broker.broker import SimulatedBroker
from qs.broker.fees import FeeModel
from qs.broker.slippage import FixedSlippage
from qs.commons.types import Symbol
from qs.market.multi_feed import MultiDataFeed
from qs.market.sector import SectorClassifier
from qs.market.types import MarketData, Timeframe
from qs.portfolio.portfolio import Portfolio
from qs.risk.basic import RiskRules
from qs.risk.portfolio_risk import PortfolioRiskManager, PortfolioRiskRules
from qs.strategy.base import Strategy

_SHANGHAI = ZoneInfo("Asia/Shanghai")
_MOUTAI = Symbol("600519")  # 食品饮料
_WULIANGYE = Symbol("000858")  # 食品饮料
_PINGAN = Symbol("601318")  # 非银金融


def _bar(symbol: Symbol, day: int, close: float) -> MarketData:
    ts = datetime(2024, 1, 2, tzinfo=_SHANGHAI) + timedelta(days=day)
    return MarketData(
        symbol=symbol,
        timestamp=ts,
        timeframe=Timeframe.DAY,
        open=close * 0.998,
        high=close * 1.005,
        low=close * 0.995,
        close=close,
        volume=50000.0,
    )


class _SimpleFeed:
    """测试用 feed。"""

    def __init__(self, bars: list[MarketData]) -> None:
        self._bars = bars

    def __iter__(self):
        return iter(self._bars)


class _BuyFirstBar(Strategy):
    """第一个 bar 全仓买入。"""

    def on_bar(self, bar: MarketData) -> None:
        if not hasattr(self, "_bought"):
            self.buy("first bar buy", quantity=None)
            self._bought = True  # type: ignore[attr-defined]


class _BuyEveryBar(Strategy):
    """每个 bar 都尝试买入 100 股。"""

    def on_bar(self, bar: MarketData) -> None:
        self.buy("daily buy 100", quantity=100)


def _make_price_series(
    symbol: Symbol, start: float, days: int, trend: float = 0.0
) -> list[MarketData]:
    """生成价格序列。"""
    bars = []
    price = start
    for i in range(days):
        price *= 1 + trend
        bars.append(_bar(symbol, i, round(price, 2)))
    return bars


def test_total_exposure_limits_multi_symbol() -> None:
    """总仓位上限：3 品种共享资金，总投资不超过权益的 60%。"""
    bars_a = _make_price_series(_MOUTAI, 10.0, 20)
    bars_b = _make_price_series(_WULIANGYE, 8.0, 20)
    bars_c = _make_price_series(_PINGAN, 15.0, 20)

    feed = MultiDataFeed(
        {
            _MOUTAI: _SimpleFeed(bars_a),
            _WULIANGYE: _SimpleFeed(bars_b),
            _PINGAN: _SimpleFeed(bars_c),
        }
    )

    config = BacktestConfig(
        symbol=_MOUTAI,
        symbols=(_MOUTAI, _WULIANGYE, _PINGAN),
        start_date=date(2024, 1, 1),
        end_date=date(2024, 12, 31),
        initial_cash=100000.0,
    )

    pf = Portfolio.create(initial_cash=100000.0)

    from qs.strategy.portfolio_strategy import PortfolioStrategy

    strat = PortfolioStrategy(
        {
            _MOUTAI: _BuyEveryBar,
            _WULIANGYE: _BuyEveryBar,
            _PINGAN: _BuyEveryBar,
        }
    )

    # 总仓位上限 60%
    rules = PortfolioRiskRules(
        base_rules=RiskRules(),
        max_total_exposure=0.6,
    )
    rm = PortfolioRiskManager(rules)

    engine = BacktestEngine(
        config=config,
        data_feed=feed,
        strategy=strat,
        risk_manager=rm,
        broker=SimulatedBroker(FixedSlippage(), FeeModel()),
        portfolio=pf,
    )

    result = engine.run()

    # 验证总仓位从未超过 60%
    for snap in result.portfolio.equity_curve:
        if snap.total_equity > 0:
            exposure = snap.position_value / snap.total_equity
            assert exposure <= 0.601, f"总仓位超限: {exposure:.2%} at {snap.timestamp}"


def test_sector_limit_blocks_same_industry() -> None:
    """行业集中度：茅台+五粮液同属食品饮料，30% 限制生效后交易笔数受限。

    验证逻辑：无限制时每天 2 笔买入（每个品种 100 股），有行业限制后
    累积买入被缩减或拒绝，交易笔数明显少于无限制场景。
    """
    # 20 天上涨行情，鼓励买入
    bars_a = _make_price_series(_MOUTAI, 10.0, 20, trend=0.005)
    bars_b = _make_price_series(_WULIANGYE, 8.0, 20, trend=0.005)

    feed_limited = MultiDataFeed(
        {
            _MOUTAI: _SimpleFeed(bars_a),
            _WULIANGYE: _SimpleFeed(bars_b),
        }
    )
    feed_free = MultiDataFeed(
        {
            _MOUTAI: _SimpleFeed(list(bars_a)),  # 复制避免迭代器耗尽
            _WULIANGYE: _SimpleFeed(list(bars_b)),
        }
    )

    config = BacktestConfig(
        symbol=_MOUTAI,
        symbols=(_MOUTAI, _WULIANGYE),
        start_date=date(2024, 1, 1),
        end_date=date(2024, 12, 31),
        initial_cash=100000.0,
    )

    from qs.strategy.portfolio_strategy import PortfolioStrategy

    # === 有行业限制 ===
    pf_limited = Portfolio.create(initial_cash=100000.0)
    strat_limited = PortfolioStrategy(
        {
            _MOUTAI: _BuyEveryBar,
            _WULIANGYE: _BuyEveryBar,
        }
    )
    classifier = SectorClassifier()
    rules = PortfolioRiskRules(
        max_total_exposure=1.0,
        max_symbol_weight=1.0,
        max_sector_weight=0.3,
    )
    rm_limited = PortfolioRiskManager(rules, sector_classifier=classifier)

    engine_limited = BacktestEngine(
        config=config,
        data_feed=feed_limited,
        strategy=strat_limited,
        risk_manager=rm_limited,
        broker=SimulatedBroker(FixedSlippage(), FeeModel()),
        portfolio=pf_limited,
    )
    result_limited = engine_limited.run()

    # === 无行业限制（对照组）===
    pf_free = Portfolio.create(initial_cash=100000.0)
    strat_free = PortfolioStrategy(
        {
            _MOUTAI: _BuyEveryBar,
            _WULIANGYE: _BuyEveryBar,
        }
    )
    rules_free = PortfolioRiskRules(max_sector_weight=1.0)  # 无行业限制
    rm_free = PortfolioRiskManager(rules_free)

    engine_free = BacktestEngine(
        config=config,
        data_feed=feed_free,
        strategy=strat_free,
        risk_manager=rm_free,
        broker=SimulatedBroker(FixedSlippage(), FeeModel()),
        portfolio=pf_free,
    )
    result_free = engine_free.run()

    # 有行业限制的交易笔数应明显少于无限制
    trades_limited = len(result_limited.portfolio.trades)
    trades_free = len(result_free.portfolio.trades)
    assert trades_limited < trades_free, (
        f"行业限制未生效: 有限制{trades_limited}笔 vs 无限制{trades_free}笔"
    )
    # 无限制时 20 天 × 2 品种 = 40 笔
    assert trades_free > 30, f"无限制交易笔数异常: {trades_free}"
    # 有限制时应该少很多
    print(f"\n行业集中度测试: 有限制{trades_limited}笔 vs 无限制{trades_free}笔")


def test_full_portfolio_risk_3_symbols() -> None:
    """完整场景：3 品种 + 3 重风控 → 正常完成回测。"""
    bars_a = _make_price_series(_MOUTAI, 10.0, 30, trend=0.002)
    bars_b = _make_price_series(_WULIANGYE, 8.0, 30, trend=0.002)
    bars_c = _make_price_series(_PINGAN, 15.0, 30, trend=0.001)

    feed = MultiDataFeed(
        {
            _MOUTAI: _SimpleFeed(bars_a),
            _WULIANGYE: _SimpleFeed(bars_b),
            _PINGAN: _SimpleFeed(bars_c),
        }
    )

    config = BacktestConfig(
        symbol=_MOUTAI,
        symbols=(_MOUTAI, _WULIANGYE, _PINGAN),
        start_date=date(2024, 1, 1),
        end_date=date(2024, 12, 31),
        initial_cash=200000.0,
    )

    pf = Portfolio.create(initial_cash=200000.0)

    from qs.strategy.portfolio_strategy import PortfolioStrategy

    strat = PortfolioStrategy(
        {
            _MOUTAI: _BuyFirstBar,
            _WULIANGYE: _BuyFirstBar,
            _PINGAN: _BuyFirstBar,
        }
    )

    classifier = SectorClassifier()
    rules = PortfolioRiskRules(
        base_rules=RiskRules(max_drawdown=0.30),
        max_total_exposure=0.8,
        max_symbol_weight=0.4,
        max_sector_weight=0.5,
    )
    rm = PortfolioRiskManager(rules, sector_classifier=classifier)

    engine = BacktestEngine(
        config=config,
        data_feed=feed,
        strategy=strat,
        risk_manager=rm,
        broker=SimulatedBroker(FixedSlippage(), FeeModel()),
        portfolio=pf,
    )

    result = engine.run()

    # 基本完整性检查
    assert result.bars_processed > 0
    assert not result.stopped_by_risk
    assert len(result.portfolio.trades) >= 2  # 至少 2 笔买入（茅台+五粮液可能受限）

    # 权益曲线完整
    assert len(result.portfolio.equity_curve) > 0

    # 最终权益合理
    final = result.portfolio.current_equity
    assert final > 0, f"权益为负: {final}"
    assert final < 300000, f"权益异常偏高: {final}"  # 不可能翻倍

    # 验证每笔交易的 symbol 都在配置中
    for trade in result.portfolio.trades:
        assert trade.symbol in (_MOUTAI, _WULIANGYE, _PINGAN)

    # 打印结果摘要
    print("\n=== 组合风控端到端测试 ===")
    print("品种: 茅台 + 五粮液 + 平安")
    print("初始资金: 200,000")
    print("风控: 总仓位≤80%, 单品种≤40%, 行业≤50%")
    print(f"交易笔数: {len(result.portfolio.trades)}")
    print(f"Bars 处理: {result.bars_processed}")
    for trade in result.portfolio.trades:
        print(f"  {trade.side} {trade.symbol} {trade.quantity}股 @ {trade.price:.2f}")
    print(f"最终权益: {final:,.2f}")
    print(f"收益率: {(final - 200000) / 200000:.2%}")
