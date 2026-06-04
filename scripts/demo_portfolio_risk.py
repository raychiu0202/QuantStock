"""Sprint 2 演示脚本：多品种组合风控对比。

选 5 只不同行业的股票，用真实数据跑两组回测：
- A 组：无组合风控（只有基础风控）
- B 组：3 重组合风控（总仓位+单品种权重+行业集中度）

对比交易行为、资金分配、最终收益的差异。
"""

from datetime import date

from qs.backtest.engine import BacktestEngine
from qs.backtest.types import BacktestConfig
from qs.broker.broker import SimulatedBroker
from qs.broker.fees import FeeModel
from qs.broker.slippage import FixedSlippage
from qs.commons.types import Symbol
from qs.market.feed import ParquetDataFeed
from qs.market.multi_feed import MultiDataFeed
from qs.market.sector import SectorClassifier
from qs.market.types import Timeframe
from qs.portfolio.portfolio import Portfolio
from qs.risk.basic import BasicRiskManager, RiskRules
from qs.risk.portfolio_risk import PortfolioRiskManager, PortfolioRiskRules
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath
from qs.strategy.builtin.ma_cross import MACrossStrategy
from qs.strategy.portfolio_strategy import PortfolioStrategy

# ========== 配置 ==========
# 选有数据、跨行业的 5 只股票
SYMBOLS = {
    "600519": "贵州茅台",  # 食品饮料
    "000858": "五粮液",  # 食品饮料（同行业，用来测行业集中度）
    "002415": "海康威视",  # 电子
    "300750": "宁德时代",  # 电力设备
    "002230": "科大讯飞",  # 计算机
}
CASH = 500_000.0
START = date(2023, 6, 1)
END = date(2025, 6, 1)

classifier = SectorClassifier()


def load_feed() -> tuple[MultiDataFeed, dict[Symbol, str]]:
    """加载数据，返回 feed 和可用品种映射。"""
    paths = StoragePath()
    store = ParquetStore()
    feeds: dict[Symbol, ParquetDataFeed] = {}
    available: dict[Symbol, str] = {}
    for code, name in SYMBOLS.items():
        sym = Symbol(code)
        data_path = paths.raw_parquet(sym, "day")
        if not data_path.exists():
            print(f"  跳过 {name}({code}): 无数据")
            continue
        feeds[sym] = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)
        available[sym] = name
    return MultiDataFeed(feeds), available


def run_backtest(
    label: str,
    risk_manager,
    feed: MultiDataFeed,
    available: dict[Symbol, str],
) -> None:
    """跑一次回测并打印结果。"""
    sym_list = list(available.keys())
    config = BacktestConfig(
        symbol=sym_list[0],
        symbols=tuple(sym_list),
        start_date=START,
        end_date=END,
        initial_cash=CASH,
    )
    pf = Portfolio.create(initial_cash=CASH)
    # 双均线交叉策略（5/20），比趋势突破更活跃
    strat = PortfolioStrategy({sym: MACrossStrategy for sym in sym_list})

    engine = BacktestEngine(
        config=config,
        data_feed=feed,
        strategy=strat,
        risk_manager=risk_manager,
        broker=SimulatedBroker(FixedSlippage(), FeeModel()),
        portfolio=pf,
    )
    result = engine.run()

    # ===== 输出 =====
    print(f"\n{'=' * 60}")
    print(f"  {label}")
    print(f"{'=' * 60}")
    print(f"品种: {', '.join(f'{name}({sym})' for sym, name in available.items())}")
    print("策略: 双均线交叉 MA(5/20)")
    print(f"资金: {CASH:,.0f}  |  周期: {START} ~ {END}")
    print(f"Bars 处理: {result.bars_processed}")

    # 交易统计
    trades = result.portfolio.trades
    buys = [t for t in trades if t.side == "buy"]
    sells = [t for t in trades if t.side == "sell"]
    print("\n--- 交易统计 ---")
    print(f"总交易: {len(trades)} 笔 (买入 {len(buys)} / 卖出 {len(sells)})")

    # 按品种统计
    print("\n--- 逐品种明细 ---")
    for sym, name in available.items():
        sym_trades = [t for t in trades if t.symbol == sym]
        sym_buys = [t for t in sym_trades if t.side == "buy"]
        sym_sells = [t for t in sym_trades if t.side == "sell"]
        sector = classifier.classify(sym)
        pos = result.portfolio.get_position(sym)
        buy_vol = sum(t.quantity for t in sym_buys)
        sell_vol = sum(t.quantity for t in sym_sells)
        print(
            f"  {name}({sym}) [{sector}]: "
            f"买{len(sym_buys)}笔({buy_vol}股) 卖{len(sym_sells)}笔({sell_vol}股) | "
            f"持仓 {pos.quantity}股 @ {pos.average_cost:.2f} | "
            f"市值 {pos.market_value:,.0f}"
        )

    # 权益结果
    equity = result.portfolio.current_equity
    ret = (equity - CASH) / CASH
    cash_left = result.portfolio.cash
    print("\n--- 最终结果 ---")
    print(f"最终权益: {equity:,.2f}")
    print(f"现金余额: {cash_left:,.2f}")
    print(f"持仓市值: {equity - cash_left:,.2f}")
    print(f"总收益率: {ret:+.2%}")

    # 行业分布
    print("\n--- 行业分布 ---")
    sector_map: dict[str, float] = {}
    for sym, pos in result.portfolio.positions.items():
        if pos.quantity > 0:
            s = classifier.classify(sym)
            sector_map[s] = sector_map.get(s, 0) + pos.market_value
    for sector, value in sorted(sector_map.items(), key=lambda x: -x[1]):
        pct = value / equity * 100 if equity > 0 else 0
        bar = "█" * int(pct / 2)
        print(f"  {sector:8s} {value:>10,.0f} ({pct:5.1f}%) {bar}")

    # 前 10 笔交易明细
    print("\n--- 交易明细（前10笔）---")
    for t in trades[:10]:
        name = available.get(t.symbol, str(t.symbol))
        print(
            f"  {t.timestamp.date()} {t.side:4s} {name}({t.symbol}) {t.quantity}股 @ {t.price:.2f}"
        )
    if len(trades) > 10:
        print(f"  ... 共 {len(trades)} 笔")


def main() -> None:
    print("Sprint 2 组合风控演示")
    print("策略: MACross 双均线交叉 MA(5/20)")
    print("\n品种行业分类:")
    for code, name in SYMBOLS.items():
        sector = classifier.classify(Symbol(code))
        print(f"  {name}({code}) → {sector}")

    print("\n正在加载数据...")
    feed_a, available = load_feed()
    if not available:
        print("无可用数据，退出")
        return

    # 重新加载第二份 feed（迭代器只能用一次）
    feed_b, _ = load_feed()

    # A 组：基础风控
    run_backtest(
        "A 组：基础风控（无组合限制）",
        BasicRiskManager(RiskRules(max_drawdown=0.30)),
        feed_a,
        available,
    )

    # B 组：组合风控
    run_backtest(
        "B 组：组合风控（总仓位≤80%, 单品种≤30%, 行业≤40%）",
        PortfolioRiskManager(
            PortfolioRiskRules(
                base_rules=RiskRules(max_drawdown=0.30),
                max_total_exposure=0.80,
                max_symbol_weight=0.30,
                max_sector_weight=0.40,
            ),
            sector_classifier=SectorClassifier(),
        ),
        feed_b,
        available,
    )


if __name__ == "__main__":
    main()
