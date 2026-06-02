"""撮合器：Broker 抽象、SimulatedBroker、SlippageModel、FeeModel。

Phase 1 仅 SimulatedBroker；Phase 3 才引入实盘 Broker。

可依赖：commons、market。
不可依赖：strategy / risk / backtest / execution / reporting。

详见：docs/architecture.md §3.5
"""
