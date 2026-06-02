"""风控：RiskManager 抽象、BasicRiskManager、RiskRules。

可依赖：commons、market、portfolio（读当前状态做检查）。
不可依赖：strategy / broker / backtest / execution / reporting。

详见：docs/architecture.md §3.6
"""
