请先阅读以下审查报告，然后做健康检查和 Phase 8~9 规划：

1. `.oversight/reports/2026-06-05-health-check.md` — 项目健康检查
2. `.oversight/reviews/2026-06-06-original-requirements-deviation.md` — 原始需求偏差分析
3. `.oversight/reports/2026-06-06-strategy-research.md` — A股量化策略调研

一、健康检查（必须做）
- 运行全部测试，输出通过/失败数
- 覆盖率检查
- ruff check + mypy + lint-imports
- 超过500行的文件清单

二、Phase 7 修复验证（必须做）
逐项确认以下 P0/P1 问题是否已修复：
- 日止损逻辑改为当日损益（`_daily_loss_exceeded` 是否使用 `daily_pnl_pct`）
- 策略异常保护（BacktestEngine.on_bar 是否有 try/except）
- 超过500行文件是否已拆分（当前 qs/web/data_pages.py=582, qs/reporting/chinese_reporter.py=536, qs/web/rotation_pages.py=517 仍未解决）

三、Phase 8 规划（基于调研报告，调整为合理的子集）
调研报告建议的 Phase 8 包含 6 个任务，经过讨论排除估值因子、板块龙头、信号推送后，实际 Phase 8 应包含：

- T8.1 参数自动优化（Optuna/Hyperopt 集成，自动搜索策略最优参数）— 实用价值高
- T8.2 行业中性化选股（改造 CrossSectionalEngine，每个行业选 Top-K，避免集中到单一热点）
- T8.3 新增 CLI 命令：`qs scan --universe hs300 --top 10`（选股扫描）和 `qs market-status`（市场温度）— 简单且实用
- T8.4 策略健康仪表盘 Web 页面（展示市场状态 + 推荐策略 + 待执行信号）

请将这 4 个 Task 拆解到 Epic → Feature → Task 层级，更新 docs/roadmap.md，含行数估算、依赖关系和验收标准。

四、Phase 9 方向（仅规划，不开发）
以下作为长期方向记录到 roadmap.md，不拆解具体 Task：
- 资金流因子（北向资金/融资融券）
- 策略自适应切换（根据市场状态自动选策略）
- 配对交易（协整检验 + 统计套利）
- 宏观因子（利率/CPI/PMI）
- 组合风险报告（VaR/CVaR/压力测试）
- 板块龙头识别
- 交易信号推送（等实盘模块成熟后）

五、输出
1. 在 `.oversight/reports/` 下输出 post-Phase 7 健康检查报告
2. 更新 `docs/roadmap.md` 追加 Phase 8 和 Phase 9 规划
