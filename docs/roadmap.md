# roadmap.md — 开发路线图
# 阶段：第五阶段 - 开发路线图
# 状态：等待用户确认

> 本文档把 Phase 1 MVP 拆解到 **Epic → Feature → Task** 三层。
> 每个 Task 是一次"AI 能稳定完成"的工作单元，控制在 **200~500 行（含测试代码）**。
> Task 内部的 SubTask 拆解留给第七阶段的 `spec.md`，本文档不深入到那个层级。
> 完成后**停止**，等待用户确认后再进入第六阶段（上下文工程）。

---

> 专业术语请查阅 [术语与知识库](glossary.md)。

---

## 1. 总览

### 1.1 Phase 1 MVP 规模估算

| 维度 | 估算 |
|---|---|
| 生产代码 | ~6,000 行 |
| 测试代码 | ~6,000~9,000 行（测试/生产 ≈ 1:1~1.5:1） |
| 总规模 | ~12,000~15,000 行 |
| Task 总数 | **约 35~40 个 Task** |
| Epic 总数 | **9 个 Epic** |
| Sprint 估算 | **6~8 个 Sprint**（每 Sprint 5~7 个 Task） |

### 1.2 Epic 列表（按依赖顺序）

| Epic | 名称 | 一句话目标 | Task 数 | 阶段 |
|---|---|---|---|---|
| **E1** | 项目基础设施 | 让项目能跑、能测、能 lint | 4 | Sprint 1 |
| **E2** | 数据层 | 能下载、存储、加载 A 股 K 线 | 6 | Sprint 1~2 |
| **E3** | 静态领域核心 | 持仓、撮合、风控的"对象骨架" | 7 | Sprint 2~3 |
| **E4** | 策略与指标 | 用户能写策略，框架提供指标 | 5 | Sprint 3 |
| **E5** | 回测引擎 | 事件循环跑起来 | 3 | Sprint 4 |
| **E6** | 报告 | 一键出 HTML | 2 | Sprint 4 |
| **E7** | 应用层与 CLI | 命令行可用 | 4 | Sprint 5 |
| **E8** | 集成与端到端测试 | 系统能信任 | 3 | Sprint 5~6 |
| **E9** | 文档与示例 | 新人 30 分钟跑通 | 3 | Sprint 6 |

### 1.3 关键依赖图

```
E1 (基础设施)
  │
  ├─► E2 (数据层)
  │     │
  │     └─► E3 (静态领域核心) ◄─────┐
  │           │                     │
  │           ├─► E4 (策略与指标) ──┤
  │           │                     │
  │           └─► E5 (回测引擎) ◄───┤
  │                 │               │
  │                 └─► E6 (报告) ──┤
  │                       │         │
  │                       └─► E7 (CLI)
  │                             │
  │                             └─► E8 (E2E 测试)
  │                                   │
  └───────────────────────────────────┴─► E9 (文档)
```

---

## 2. Epic 1：项目基础设施

> **目标**：让 `qs/` 包能 import、能跑测试、能 lint、依赖规则有保障。
> **完成后能做的演示**：`pytest` 跑通一个空测试，`ruff check` 无错。

### Feature 1.1：项目骨架

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T1.1.1** | 创建 pyproject.toml + requirements.txt + requirements-dev.txt | ~50 | — | `pip install -e .` 成功；`pip install -r requirements-dev.txt` 成功 | P0 |
| **T1.1.2** | 创建 qs/ 包结构与所有 `__init__.py`（空） | ~30 | T1.1.1 | `python -c "import qs.market, qs.storage, ..."` 全部成功 | P0 |
| **T1.1.3** | 配置 ruff + mypy + pre-commit | ~80 | T1.1.1 | `ruff check .` 通过；`mypy qs/` 通过；`pre-commit run --all-files` 通过 | P0 |

### Feature 1.2：横切关注点（commons）

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T1.2.1** | Clock 抽象 + SystemClock + SimulatedClock + 单测 | ~250 | T1.1.2 | `clock.now()` 返回时间；`clock.advance_to(t)` 正确推进；测试覆盖 ≥ 90% | P0 |
| **T1.2.2** | loguru 包装的 `get_logger()` + 单测 | ~150 | T1.1.2 | 日志按级别正确输出到控制台和文件 | P0 |
| **T1.2.3** | Settings（pydantic-settings）+ 单测 | ~200 | T1.1.2 | 能从 toml 与环境变量加载配置；CLI 参数能覆盖 | P0 |
| **T1.2.4** | 共享类型（Money、Percentage、Symbol 等 value objects） | ~200 | T1.1.2 | 类型可被全项目复用；测试覆盖 | P0 |

### Feature 1.3：测试基础设施

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T1.3.1** | pytest 配置 + conftest.py（共享 fixture） + pytest-cov | ~100 | T1.1.1 | `pytest` 跑空测试无错；`pytest --cov` 输出报告 | P0 |
| **T1.3.2** | import-linter 配置（按 architecture.md §5 矩阵） | ~80 | T1.1.2 | `lint-imports` 命令通过；故意违反规则时报错 | P0 |

**Epic 1 总行数估算：~1,140 行（含测试）**

---

## 3. Epic 2：数据层

> **目标**：能从 akshare 下载 A 股日/周线数据，存为 Parquet，并能加载回内存。
> **完成后能做的演示**：`python -m qs download --symbol 510300 --start 2020-01-01 --end 2024-12-31` 下载并存储成功。

### Feature 2.1：行情数据类型

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T2.1.1** | MarketData（frozen dataclass）+ Timeframe 枚举 + 单测 | ~250 | T1.2.4 | 字段完整；不可变性测试通过；时间戳带时区 | P0 |

### Feature 2.2：存储层

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T2.2.1** | StoragePath 路径约定工具 + 单测 | ~150 | T1.2.4 | 跨平台路径正确（用 pathlib.Path）；macOS/Linux/Windows 三平台测试 | P0 |
| **T2.2.2** | ParquetStore（写入/读取 Parquet） + 单测 | ~300 | T2.1.1, T2.2.1 | 写入 DataFrame 后读取一致；测试覆盖异常场景（文件损坏、磁盘满等 mock） | P0 |
| **T2.2.3** | DataValidator（数据完整性校验） + 单测 | ~250 | T2.1.1 | 检测空值、价格异常（high<low 等）、缺日；测试覆盖各类异常 | P0 |

### Feature 2.3：数据加载与下载

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T2.3.1** | DataFeed 抽象基类 + ParquetDataFeed（从 Parquet 读 + 复权应用 + 停牌过滤） + 单测 | ~400 | T2.1.1, T2.2.2 | 迭代器接口正确；前复权计算正确；volume==0 的 Bar 被跳过（D3、D4 决策落地） | P0 |
| **T2.3.2** | AkshareDataLoader（下载 + 复权因子获取 + 校验 + 存储） + 单测（mock 网络） | ~350 | T2.2.2, T2.2.3 | 下载成功；复权因子正确存储；网络失败时优雅报错；不真实联网测试（mock） | P0 |

**Epic 2 总行数估算：~1,700 行**

---

## 4. Epic 3：静态领域核心

> **目标**：定义持仓、账户、撮合、风控的"静态对象"。这些对象本身不驱动流程，但被引擎调度。
> **完成后能做的演示**：单元测试可以独立验证每个对象的行为。

### Feature 3.1：持仓与账户

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T3.1.1** | Position（含 apply_trade / update_market_price / 业务规则 R1、R2、R6）+ 单测 | ~350 | T2.1.1, T1.2.4 | 买入更新平均成本正确；卖出更新已实现盈亏正确；不允许做空；非 100 整数倍抛错 | P0 |
| **T3.1.2** | EquitySnapshot + Portfolio（聚合根：cash + positions + apply_trade + snapshot）+ 单测 | ~400 | T3.1.1 | 单标的应用 Trade 后现金与持仓更新一致；snapshot 正确；初始资金正确 | P0 |
| **T3.1.3** | PortfolioView（只读视图，给策略用） + 单测 | ~200 | T3.1.2 | 全部属性只读；无任何 setter / modify 方法（D5 决策落地） | P0 |

### Feature 3.2：撮合器

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T3.2.1** | SlippageModel 抽象 + FixedSlippage + 单测 | ~150 | T1.2.4 | 买入加滑点、卖出减滑点正确 | P0 |
| **T3.2.2** | FeeModel（commission + stamp_duty，按 R4、R5 决策）+ 单测 | ~200 | T1.2.4 | 买入只收佣金；卖出收佣金 + 印花税 | P0 |
| **T3.2.3** | Broker 抽象 + SimulatedBroker（用收盘价撮合，调 SlippageModel 与 FeeModel）+ 单测 | ~400 | T2.1.1, T3.1.2, T3.2.1, T3.2.2 | 撮合价正确；产出 Trade 含 commission 与 stamp_duty；返回完整 Trade（D2 决策落地） | P0 |

### Feature 3.3：风控

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T3.3.1** | RiskManager 抽象 + RiskRules 配置 + BasicRiskManager（5 条规则：仓位上限/单日止损/最大回撤/卖出校验/手数校验）+ 单测 | ~450 | T2.1.1, T3.1.2 | 各条规则单独测试通过；触发后正确拒绝或调整；should_stop 接口正确 | P0 |

**Epic 3 总行数估算：~2,150 行**

---

## 5. Epic 4：策略与指标

> **目标**：用户能继承 Strategy 类写自己的策略；框架提供 4 个常用指标；提供 1 个演示策略。

### Feature 4.1：指标

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T4.1.1** | Indicator 抽象基类 + SMA + 单测 | ~200 | T2.1.1 | 增量更新正确；warm-up 期 is_ready() 返回 False | P0 |
| **T4.1.2** | EMA + 单测 | ~150 | T4.1.1 | 增量更新正确；与 pandas 计算结果一致 | P0 |
| **T4.1.3** | RSI + 单测 | ~200 | T4.1.1 | 增量更新正确；范围 [0, 100] | P0 |
| **T4.1.4** | MACD + 单测 | ~200 | T4.1.2 | 三条线（MACD、Signal、Hist）计算正确 | P1 |

### Feature 4.2：策略基类与演示策略

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T4.2.1** | Strategy 抽象基类（on_bar / on_start / on_finish / buy / sell / portfolio_view 注入）+ 单测 | ~350 | T2.1.1, T3.1.3, T3.3.1 | 子类能通过；buy/sell 产生 Signal；Signal 队列 drain_signals 正确 | P0 |
| **T4.2.2** | MACrossStrategy（双均线交叉演示）+ 单测 | ~250 | T4.1.1, T4.2.1 | 金叉买入、死叉卖出；reason 字段含具体描述 | P0 |

**Epic 4 总行数估算：~1,350 行**

---

## 6. Epic 5：回测引擎

> **目标**：把所有组件串起来跑完整回测。
> **完成后能做的演示**：内部调用 `BacktestEngine.run()` 能跑通，但还没接 CLI。

### Feature 5.1：引擎本体

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T5.1.1** | BacktestConfig + BacktestResult（含元数据：symbol、参数、数据 SHA256、Python 版本）+ 单测 | ~250 | T1.2.4 | 元数据完整；可序列化用于可复现性验证（R7） | P0 |
| **T5.1.2** | BacktestEngine 主循环（run + step，按 domain_model.md §3 伪代码实现）+ 单测 | ~500 | T2.3.1, T3.1.2, T3.2.3, T3.3.1, T4.2.1, T5.1.1, T1.2.1 | 用 mock 组件跑通主循环；step 单步推进正确；风控 stop 触发后正确终止 | P0 |

**Epic 5 总行数估算：~750 行**

---

## 7. Epic 6：报告

> **目标**：把回测结果输出为 HTML 报告 + CSV 明细。

### Feature 6.1：报告器

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T6.1.1** | Reporter 抽象 + CSV formatters（trades.csv, equity.csv）+ 单测 | ~250 | T3.1.2 | CSV 字段完整；编码 UTF-8 with BOM（兼容 Excel） | P0 |
| **T6.1.2** | QuantStatsReporter（基于 QuantStats 生成 HTML）+ 单测 | ~250 | T6.1.1, T3.1.2 | HTML 文件可正常打开；包含收益曲线、回撤、夏普等基础图表 | P0 |

**Epic 6 总行数估算：~500 行**

---

## 8. Epic 7：应用层与 CLI

> **目标**：用户从命令行就能完成"下载 → 回测 → 看报告"全流程。

### Feature 7.1：应用编排

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T7.1.1** | run_backtest() 一站式函数（装配所有组件并跑引擎）+ 单测 | ~300 | T5.1.2, T6.1.2 | 输入参数正确装配组件；返回 BacktestResult + 报告路径 | P0 |
| **T7.1.2** | BacktestRunner（Builder 模式，便于 Notebook 调参）+ 单测 | ~250 | T7.1.1 | 链式调用流畅；可只覆盖部分参数其余用默认 | P0 |

### Feature 7.2：CLI

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T7.2.1** | CLI 主入口（`qs/__main__.py` + click group）+ download 子命令 | ~250 | T2.3.2, T7.1.1 | `python -m qs download --symbol 510300 --start ... --end ...` 下载成功 | P0 |
| **T7.2.2** | run-backtest 子命令 | ~250 | T7.1.1 | `python -m qs run-backtest --symbol 510300 --strategy ma_cross ...` 完整跑通并输出报告 | P0 |

**Epic 7 总行数估算：~1,050 行**

---

## 9. Epic 8：集成与端到端测试

> **目标**：通过端到端测试证明系统正确、可复现、跨平台。

### Feature 8.1：集成测试

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T8.1.1** | 集成测试：双均线策略 + 510300 数据 + 完整流程 | ~250 | T7.1.1 | 用预置的 fixture 数据跑通；结果与基线 hash 比对一致（T1 场景） | P0 |
| **T8.1.2** | 集成测试：风控触发场景（单日 -5%、回撤 -20%） | ~250 | T5.1.2, T7.1.1 | 风控规则按预期触发；记录在元数据 | P0 |

### Feature 8.2：端到端测试

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T8.2.1** | E2E：CLI 完整流程（download + run-backtest，断言报告文件存在 + 字段正确） | ~300 | T7.2.1, T7.2.2 | 子进程调用 CLI；产出 HTML + CSV；用 regex / BeautifulSoup 校验关键字段 | P0 |

**Epic 8 总行数估算：~800 行**

---

## 10. Epic 9：文档与示例

> **目标**：让一个新人（或 AI）能在 30 分钟内跑通。

### Feature 9.1：README

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T9.1.1** | README.md（安装、快速开始、目录结构说明） | ~250 | T8.2.1 | 包含安装步骤、3 行命令跑通示例、目录结构图 | P0 |

### Feature 9.2：Jupyter 教程（P1，可后置）

| Task ID | 名称 | 行数 | 依赖 | 验收 | P |
|---|---|---|---|---|---|
| **T9.2.1** | 教程 1：下载数据并可视化（matplotlib） | ~200 | T7.2.1 | notebook 能跑通；展示 K 线图 | P1 |
| **T9.2.2** | 教程 2：写一个简单策略并回测 | ~200 | T7.2.2 | notebook 能跑通；展示回测报告 | P1 |
| **T9.2.3** | 教程 3：解读 QuantStats 报告 | ~150 | T9.2.2 | 讲解夏普、回撤、月度热力图等 | P1 |

**Epic 9 总行数估算：~800 行（含 P1）**

---

## 11. Sprint 排期（建议）

> 1 Sprint = 5~7 个 Task = ~1 周（按 AI 协作节奏）。
> 实际节奏可在第六阶段建立 context/ 后由您决定。

| Sprint | 任务 | 行数 | 完成里程碑 |
|---|---|---|---|
| **S1** | T1.1.* + T1.2.* + T1.3.* | ~1,140 | 项目骨架 + commons 完成 |
| **S2** | T2.1.* + T2.2.* | ~700 | 存储层完成 |
| **S3** | T2.3.* + T3.1.* | ~1,050 | 数据加载 + 持仓账户完成 |
| **S4** | T3.2.* + T3.3.* + T4.1.* | ~1,400 | 撮合 + 风控 + 指标完成 |
| **S5** | T4.2.* + T5.1.* | ~1,100 | 策略 + 引擎完成；内部可跑回测 |
| **S6** | T6.1.* + T7.1.* | ~800 | 报告 + 应用编排完成 |
| **S7** | T7.2.* + T8.1.* | ~800 | CLI + 集成测试完成 |
| **S8** | T8.2.* + T9.1.* + T9.2.* | ~750 | E2E + 文档完成；**MVP 上线** |

**总计：** 6 个 Sprint ≈ 6 周（保守估算）；如果 P1 后置则 MVP 约 5 个 Sprint ≈ 5 周。

---

## 12. Phase 1 完成标准（再强调）

> 与 prd.md §5.3 一致，本节是"清单"形式，便于 Sprint 8 末做最终验收。

- [ ] 故事 1：均线策略回测沪深 300 ETF 能跑通
- [ ] 故事 2：换标的（上证 50 ETF）也能跑通
- [ ] 同一参数两次回测结果完全一致（hash 比对）
- [ ] 核心域测试覆盖率 ≥ 80%
- [ ] 整体测试覆盖率 ≥ 75%
- [ ] 单文件 < 500 行，单函数 < 50 行
- [ ] macOS / Linux / Windows 三平台都能跑
- [ ] README + 教程 1（最低限度）可让新人 30 分钟跑通
- [ ] prd.md §3.1 表中所有 P0 功能完成

---

## 13. 第五阶段产出总结

✅ 已完成：
1. Phase 1 MVP 规模估算（~12,000~15,000 行，35~40 个 Task）
2. **9 个 Epic** 按 dependency 顺序排列
3. **37 个 Task** 逐一定义（行数、依赖、验收标准、优先级）
4. **8 个 Sprint** 排期建议（~6 周）
5. 关键依赖图（哪些可并行、哪些串行）
6. Phase 1 完成验收清单

⏸️ **本阶段停止点**：本文档完成后立即停止。

🚦 **下一步等待用户操作**：
- 确认无误后回复 **"进入第六阶段"**，我将开始建立 `docs/` 和 `context/` 目录结构（上下文工程），为第七阶段开发执行做准备

---

**文档版本：** v1.0
**生成时间：** 2026-06-02
**上一阶段：** architecture.md（已确认）
**下一阶段：** 第六阶段 - 上下文工程（待用户确认后启动）

---

## 14. Phase 2 实施记录（2026-06-03 ~ 2026-06-04）

> Phase 2 于 2026-06-03 启动，2026-06-04 完成。6 个 Sprint，31 个新增 Task。

### 14.1 Phase 2 实际规模

| 维度 | 估算 | 实际 |
|------|------|------|
| 生产代码 | ~2,000 行 | ~4,000 行（含 web/simulation） |
| 测试代码 | ~2,000 行 | ~3,500 行 |
| Sprint 数 | 6 | 6 |
| 新增测试 | ~200 | 158（531 - 373） |

### 14.2 Sprint 交付记录

| Sprint | 交付物 | 测试数 |
|--------|--------|--------|
| Sprint 1 | MultiDataFeed + PortfolioStrategy + 引擎扩展 | 381 |
| Sprint 2 | PortfolioRiskManager + SectorClassifier | 417 |
| Sprint 3 | 相关性矩阵 + 业绩归因 + 组合评估 | 465 |
| Sprint 4 | 组合报告 + CLI portfolio-backtest + E2E | 497 |
| Sprint 5 | 权重分配 + 行业分析 + 组合优化器 | 528 |
| Sprint 6 | 用户手册 + 设计文档 + 测试文档 + import-linter | 531 |

### 14.3 Phase 2 完成指标

- 531 测试全绿
- 80% 覆盖率（阈值 75%）
- 8/8 import-linter 合约
- 0 ruff lint 问题
- 三份 Word 文档（用户手册/详细设计/测试说明）

---

## 15. Phase 3 路线图 — 统一回测与实盘架构

> **核心目标**：同一份策略代码，切环境即可从回测切换到模拟盘/实盘。

### 15.1 Phase 3 Sprint 排期（7 个 Sprint，无 Docker）

| Sprint | 主题 | 关键交付 | 测试数 |
|--------|------|----------|--------|
| Sprint 1 | Environment 环境抽象 | `Environment`/`EnvironmentConfig`/`LiveDataFeed` | 599 |
| Sprint 2 | PaperBroker + 订单状态机 | `PaperBroker`/`OrderStatus`/`PaperEngine.scan_bars()` | 618 |
| Sprint 3 | LiveBroker + TradingEngine + CLI | `LiveBroker`/`TradingEngine`/`paper-trade`/`live-trade` | 644 |
| Sprint 4 | 实盘风控 | `LiveRiskManager`/`CapitalLimitRule`/`CircuitBreaker` | 678 |
| Sprint 5 | Web Dashboard API | 实时状态/持仓/信号/风控/回测历史 API | 688 |
| Sprint 6 | 集成测试 | Paper E2E + Environment 切换 + LiveRisk 集成 | 693 |
| Sprint 7 | 收尾文档 | current_sprint + roadmap 更新 | 693 |

### 15.2 实际规模

| 维度 | 估算 | 实际 |
|------|------|------|
| 生产代码 | ~2,300 行 | ~1,600 行 |
| 测试代码 | ~1,500 行 | ~1,200 行 |
| Sprint 数 | 8 | 7（跳过 Docker） |
| 最终测试数 | — | 693 |

### 15.3 Phase 3 完成指标

- 693 测试全绿
- 9/9 import-linter 合约
- 0 ruff lint 问题
- mypy 仅 baostock stubs 警告
- 新增模块：broker/live_broker, risk/live_risk, risk/capital_limit, risk/circuit_breaker, execution/trading_engine, web/dashboard

### 15.3 关键依赖

```
Sprint 1 → Sprint 2 → Sprint 3 → Sprint 4 → Sprint 5 → Sprint 6 → Sprint 7 → Sprint 8
```

---

## 16. Phase 4 路线图 — AI 辅助量化研究（可选）

> **核心目标**：引入简单 ML 辅助因子挖掘，不做 RL/LLM。

### 16.1 主题

| 主题 | 内容 | 预估行数 |
|------|------|----------|
| 因子挖掘 | LightGBM/XGBoost 多因子选股 | ~800 |
| 因子分析 | Alphalens 因子有效性检验 | ~400 |
| 实验跟踪 | MLflow 实验记录与对比 | ~400 |
| AutoML（远期） | 自动特征工程 + 超参搜索 | ~600 |

### 16.2 预估规模

- 3~4 个 Sprint
- 新增 ~2,500 行
- 新依赖：LightGBM、MLflow、Alphalens

---

## 17. 全景时间线

```
Phase 1: 单品种回测          ████████████████ (7 Sprints, ✅ 完成)
Phase 2: 多品种组合          ████████████████ (6 Sprints, ✅ 完成)
Phase 2.5: 覆盖率补齐       ██ (1 Sprint, ✅ 完成)
Phase 3: 回测实盘统一       ████████████████ (7 Sprints, ✅ 完成)
Phase 4: AI辅助量化研究     ████████████████ (3 Sprints, ✅ 完成)
Phase 5: 多股数据管道+截面ML ████████████████ (3 Sprints, ✅ 完成)
Phase 6: Web可视化增强      ████████████████ (2 Sprints, ✅ 完成)
```

---

## 18. Phase 4 实施记录（2026-06-04）

> Phase 4 于 2026-06-04 完成。3 个 Sprint，AI 辅助量化研究。

### 18.1 关键交付

| 模块 | 内容 |
|------|------|
| `qs/factor/` | 因子引擎（FactorEngine + 14 个因子）+ 因子分析（IC/IR/评级） |
| `qs/ml/` | ML 训练器（LightGBM/XGBoost）+ 数据集切分 + 实验追踪 |
| `qs/strategy/builtin/` | MLScoringStrategy（ML 评分策略） |

### 18.2 完成指标

- 824 测试全绿
- 14 个技术因子（动量/波动率/成交量/技术形态）
- LightGBM + XGBoost 双模型支持
- 单股 ML R² 从负值提升到正值

---

## 19. Phase 5 实施记录（2026-06-04）

> Phase 5 于 2026-06-04 完成。3 个 Sprint，多股数据管道 + 截面因子/ML。

### 19.1 关键交付

| 模块 | 内容 |
|------|------|
| `qs/market/universe.py` | 股票池管理（HS300/ZZ500/自定义） |
| `qs/market/batch_loader.py` | 批量下载（进度条+重试+限速） |
| `qs/factor/pipeline.py` | 多股因子面板（Panel DataFrame） |
| `qs/factor/analysis/cross_sectional.py` | 截面 IC/IR/分层收益分析 |
| `qs/ml/cross_sectional_trainer.py` | 多股截面 ML 训练 + Top-N 选股 |
| `qs/strategy/builtin/ml_top_n.py` | MLTopN 轮动策略 |
| `qs/backtest/cross_sectional_engine.py` | 多股轮动回测引擎 + Walk-forward |

### 19.2 真实数据验证

- HS300 共 327 只股票成功下载（BaoStock）
- 截面 IC 分析：所有因子 IR 不再为 nan（单股 IR=nan 问题已解决）
- ML 训练：多股数据 R²=0.0318（单股 R²=-1.85）
- Walk-forward 回测（消除前视偏差）：**+535.07%**，夏普 3.09

---

## 20. Phase 6 实施记录（2026-06-04）

> Phase 6 于 2026-06-04 完成。2 个 Sprint，Web 可视化增强。

### 20.1 关键交付

| 模块 | 内容 |
|------|------|
| `qs/web/factor_pages.py` | 因子分析页面（IC 趋势图 + 评级表 + 分层收益） |
| `qs/web/ml_pages.py` | ML 实验页面（训练对比 + 特征重要性 + 股票评分） |
| `qs/web/nav.py` | 统一导航栏 + 共享 CSS |
| `qs/web/data_pages.py` | 数据管理页面（标的列表 + 存储统计） |

### 20.2 完成指标

- 906 测试全绿
- 统一导航栏覆盖 7 个页面（首页/回测/对比/因子/ML/行情/数据管理）
- Walk-forward 滚动训练模式（消除前视偏差）

---

## 21. 项目总规模

| 维度 | Phase 1 估算 | 实际（Phase 1~6） |
|------|-------------|-------------------|
| 生产代码 | ~6,000 行 | 15,684 行（118 文件） |
| 测试代码 | ~6,000 行 | 14,321 行（108 文件） |
| 测试数 | ~400 | 906 |
| 模块数 | 9 个 Epic | 15 个模块 |
| Sprint 数 | 8 | 29 |

---

**文档版本：** v3.0
**最后更新：** 2026-06-04
**Phase 1 状态：** ✅ 完成
**Phase 2 状态：** ✅ 完成
**Phase 3 状态：** ✅ 完成
**Phase 4 状态：** ✅ 完成
**Phase 5 状态：** ✅ 完成
**Phase 6 状态：** ✅ 完成
