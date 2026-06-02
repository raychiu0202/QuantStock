"""回测引擎：BacktestEngine、BacktestConfig、BacktestResult。

可依赖：所有领域模块（market / strategy / portfolio / broker / risk / commons）。
不可依赖：execution / reporting（避免循环依赖）。

详见：docs/architecture.md §3.7
"""
