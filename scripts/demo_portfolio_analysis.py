"""Sprint 3 演示：多品种回测 + 完整分析（相关性 + 归因 + 组合指标）。"""

from datetime import date

from qs.backtest.engine import BacktestEngine
from qs.backtest.types import BacktestConfig
from qs.broker.broker import SimulatedBroker
from qs.broker.fees import FeeModel
from qs.broker.slippage import FixedSlippage
from qs.commons.types import Symbol
from qs.execution.portfolio_evaluator import PortfolioEvaluator
from qs.market.feed import ParquetDataFeed
from qs.market.multi_feed import MultiDataFeed
from qs.market.sector import SectorClassifier
from qs.market.types import Timeframe
from qs.portfolio.attribution import PerformanceAttribution
from qs.portfolio.correlation import CorrelationMatrix
from qs.portfolio.portfolio import Portfolio
from qs.risk.basic import RiskRules
from qs.risk.portfolio_risk import PortfolioRiskManager, PortfolioRiskRules
from qs.storage.parquet_store import ParquetStore
from qs.storage.paths import StoragePath
from qs.strategy.builtin.ma_cross import MACrossStrategy
from qs.strategy.portfolio_strategy import PortfolioStrategy

SYMBOLS = {
    "600519": "贵州茅台",
    "000858": "五粮液",
    "002415": "海康威视",
    "300750": "宁德时代",
    "002230": "科大讯飞",
}
CASH = 500_000.0
START = date(2023, 6, 1)
END = date(2025, 6, 1)


def main() -> None:
    classifier = SectorClassifier()

    # 加载数据
    paths = StoragePath()
    store = ParquetStore()
    feeds = {}
    for code, name in SYMBOLS.items():
        sym = Symbol(code)
        data_path = paths.raw_parquet(sym, "day")
        if not data_path.exists():
            print(f"跳过 {name}({code}): 无数据")
            continue
        feeds[sym] = ParquetDataFeed(sym, Timeframe.DAY, store, data_path)

    if not feeds:
        print("无数据")
        return

    available = {s: SYMBOLS[str(s)] for s in feeds}

    # 跑回测
    sym_list = list(feeds.keys())
    config = BacktestConfig(
        symbol=sym_list[0],
        symbols=tuple(sym_list),
        start_date=START,
        end_date=END,
        initial_cash=CASH,
    )
    pf = Portfolio.create(initial_cash=CASH)
    strat = PortfolioStrategy({s: MACrossStrategy for s in sym_list})
    rm = PortfolioRiskManager(
        PortfolioRiskRules(
            base_rules=RiskRules(max_drawdown=0.30),
            max_total_exposure=0.80,
            max_symbol_weight=0.30,
            max_sector_weight=0.40,
        ),
        sector_classifier=classifier,
    )

    engine = BacktestEngine(
        config=config,
        data_feed=MultiDataFeed(feeds),
        strategy=strat,
        risk_manager=rm,
        broker=SimulatedBroker(FixedSlippage(), FeeModel()),
        portfolio=pf,
    )
    engine.run()

    # 提取价格序列（用于相关性计算）
    for sym in feeds:
        feeds[sym] = ParquetDataFeed(sym, Timeframe.DAY, store, paths.raw_parquet(sym, "day"))
    price_series = {}
    for sym, feed in feeds.items():
        price_list = [bar.close for bar in feed]
        if price_series:
            # 对齐长度
            min_len = min(len(price_list), min(len(v) for v in price_series.values()))
            price_series[sym] = price_list[:min_len]
            for k in price_series:
                price_series[k] = price_series[k][:min_len]
        else:
            price_series[sym] = price_list

    print("=" * 60)
    print("  Sprint 3 多品种回测分析报告")
    print("=" * 60)

    # 1. 组合级指标
    print("\n【1. 组合级指标】")
    ev = PortfolioEvaluator()
    metrics = ev.evaluate(pf, prices=price_series)
    print(ev.format_report(metrics))

    # 2. 相关性矩阵
    print("\n【2. 品种相关性矩阵】")
    if len(price_series) >= 2:
        cm = CorrelationMatrix(price_series)
        syms = cm.symbols
        # 表头
        header = "        " + "  ".join(f"{str(s):>7s}" for s in syms)
        print(header)
        for _, row_sym in enumerate(syms):
            row = f"{str(row_sym):>7s}"
            for _, col_sym in enumerate(syms):
                corr = cm.get(row_sym, col_sym)
                row += f"  {corr:7.3f}"
            print(row)

        print(f"\n平均相关系数: {cm.average_correlation():.3f}")
        print("最高相关性品种对:")
        for a, b, c in cm.find_most_correlated(top=3):
            print(f"  {available.get(a, a)}-{available.get(b, b)}: {c:.3f}")

    # 3. 业绩归因
    print("\n【3. 逐品种业绩归因】")
    attr = PerformanceAttribution(pf)
    for sym, report in attr.by_symbol.items():
        name = available.get(sym, str(sym))
        sector = classifier.classify(sym)
        print(
            f"  {name}({sym}) [{sector}]:\n"
            f"    收益贡献: {report.total_pnl:+,.0f} ({report.return_contribution:+.2%})\n"
            f"    已实现: {report.realized_pnl:+,.0f} | 未实现: {report.unrealized_pnl:+,.0f}\n"
            f"    交易 {report.num_trades}笔 | 权重 {report.weight_contribution:.1%}"
        )

    if attr.top_performer and attr.worst_performer:
        best_name = available.get(attr.top_performer.symbol, str(attr.top_performer.symbol))
        worst_name = available.get(attr.worst_performer.symbol, str(attr.worst_performer.symbol))
        print(f"\n  最佳贡献: {best_name} ({attr.top_performer.total_pnl:+,.0f})")
        print(f"  最大拖累: {worst_name} ({attr.worst_performer.total_pnl:+,.0f})")

    # 4. 行业分布
    print("\n【4. 行业分布】")
    sector_map: dict[str, float] = {}
    for sym, pos in pf.positions.items():
        if pos.quantity > 0:
            s = classifier.classify(sym)
            sector_map[s] = sector_map.get(s, 0) + pos.market_value
    equity = pf.current_equity
    for sector, value in sorted(sector_map.items(), key=lambda x: -x[1]):
        pct = value / equity * 100 if equity > 0 else 0
        bar = "█" * int(pct / 2)
        print(f"  {sector:8s} {value:>10,.0f} ({pct:5.1f}%) {bar}")


if __name__ == "__main__":
    main()
