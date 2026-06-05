# decision_log.md — 决策日志

> **本项目所有关键决策的唯一权威来源**。
> 任何决策变更必须更新本文件，不允许散落在邮件/对话/issue 中。
> 第七阶段每个 Task 开发前必读本文件。

---

## 0. 阅读指南

- 决策按时间顺序追加（最新的放在最下面）
- 每条决策包含：**编号 / 决策日期 / 决策内容 / 决策原因 / 影响范围**
- 一旦写入本文件，**任何人（含 AI）不得擅自修改**；变更需走"决策变更"流程（在文末追加新条目，注明撤销哪条旧条目）

---

## 1. 项目级硬约束（Phase 1 全程有效）

### DEC-001 ~ DEC-008：项目主体决策（2026-06-02）

> 来源：market_research.md §6（已确认）

| 编号 | 决策项 | 值 | 原因 |
|---|---|---|---|
| **DEC-001** | 目标市场 | 仅 A 股（沪深交易所股票/ETF） | 用户当前关注中国市场 |
| **DEC-002** | 数据频率 | 日线 / 周线 | 不做日内交易，降低数据规模与复杂度 |
| **DEC-003** | Phase 1 资产数 | 单品种 | MVP 范围最小化，先把流程跑通 |
| **DEC-004** | 实盘交易 | Phase 1~3 全程无实盘，仅回测 | 风险隔离；先把回测做扎实 |
| **DEC-005** | AI 深度 | 大道至简；Phase 4 轻量 ML 可选 | 不为 AI 而 AI；RL/LLM 不做 |
| **DEC-006** | 运行平台 | 跨平台（macOS + Linux + Windows） | 用户多平台开发 |
| **DEC-007** | 包管理 | pip + requirements.txt | 学习成本低；不引入 uv / Poetry |
| **DEC-008** | 数据源 | akshare（免费） | 用户暂无付费数据账号 |

### DEC-009 ~ DEC-016：Phase 1 MVP 参数（2026-06-02）

> 来源：prd.md §6（已确认）

| 编号 | 决策项 | 值 |
|---|---|---|
| **DEC-009** | 演示策略 | 双均线交叉（MA 5 / MA 20） |
| **DEC-010** | 演示标的 | 沪深 300 ETF（510300） |
| **DEC-011** | 初始模拟资金 | 1,000,000 元 |
| **DEC-012** | 滑点模型 | 固定 0.1%（买入 +0.1%、卖出 -0.1%） |
| **DEC-013** | 佣金费率 | 万分之三（0.03%）+ 卖出印花税 0.1% |
| **DEC-014** | 回测时段 | 2015-01-01 ~ 2024-12-31（10 年） |
| **DEC-015** | 优先级调整 | F10 基础风控升为 P0，F14 Jupyter 示例保持 P1 |
| **DEC-016** | 项目目录命名 | `qs/`（quantitative system 简称） |

### DEC-017 ~ DEC-022：领域业务规则（2026-06-02）

> 来源：domain_model.md §7（已确认）

| 编号 | 决策项 | 值 | 派生代码约定 |
|---|---|---|---|
| **DEC-017** | 做空支持 | Phase 1 不留空头接口 | Position.quantity ≥ 0；Signal.direction 只有 Long |
| **DEC-018** | 部分成交 | 不模拟 | Trade 结构不含 partial_fill 字段 |
| **DEC-019** | 停牌 / 涨跌停 | 停牌跳过该 Bar，涨跌停按收盘价成交 | DataFeed 加载阶段 volume==0 跳过 |
| **DEC-020** | 复权方式 | 前复权（默认） | 存原始价 + 复权因子；加载时应用前复权 |
| **DEC-021** | 策略访问持仓 | 只读 PortfolioView | 无 setter / modify 方法 |
| **DEC-022** | 多周期指标 | Phase 1 不支持 | Indicator 单 timeframe |

### DEC-023：实施策略（2026-06-02）

> 来源：prd.md §1.4

| 项 | 值 |
|---|---|
| **决策** | 自建代码 + 直接引入工具库，**不基于开源项目二次开发** |
| **判断标准** | 单一职责的工具库（如 akshare、QuantStats、loguru）→ 直接引入；完整框架（如 Backtrader、vn.py、Qlib）→ 仅借鉴架构思想，不引入代码 |
| **借鉴对象** | Backtrader（事件驱动主循环）、vn.py（EventEngine + Gateway）、Qlib（数据层目录组织） |

### DEC-024 ~ DEC-031：技术实现细节（2026-06-02，架构师决策）

> 来源：architecture.md §13

| 编号 | 决策项 | 值 |
|---|---|---|
| **DEC-024** | 依赖锁定文件 | requirements.txt + requirements-dev.txt（pip freeze） |
| **DEC-025** | import-linter | 引入，强制校验 architecture.md §5 依赖矩阵 |
| **DEC-026** | mypy 严格度 | 核心域 strict（market/portfolio/broker/risk/strategy/backtest），其他默认 |
| **DEC-027** | 包元信息 | pyproject.toml（PEP 621） |
| **DEC-028** | CLI 框架 | click |
| **DEC-029** | 配置文件格式 | toml + CLI 参数覆盖 |
| **DEC-030** | 日志输出 | 同时输出控制台（INFO+）和文件（DEBUG+），按日轮转 |
| **DEC-031** | 测试覆盖率门槛 | 核心域 ≥ 80%，整体 ≥ 75%，未达 CI 失败 |

### DEC-032 ~ DEC-039：技术栈最终选型（2026-06-02）

> 来源：architecture.md §9

| 编号 | 库 | 版本约束 | 用途 |
|---|---|---|---|
| **DEC-032** | python | >=3.11 | 运行时 |
| **DEC-033** | pandas | >=2.0,<3.0 | DataFrame |
| **DEC-034** | numpy | >=1.24 | 数值计算 |
| **DEC-035** | pyarrow | >=14.0 | Parquet |
| **DEC-036** | akshare | >=1.12 | A 股数据 |
| **DEC-037** | quantstats | >=0.0.62 | 绩效报告 |
| **DEC-038** | loguru | >=0.7 | 日志 |
| **DEC-039** | pydantic + pydantic-settings | >=2.5,<3.0 / >=2.1 | 配置（仅基础设施层） |

### DEC-040：明确不引入清单（Phase 1~3 全程）

| 项 | 状态 |
|---|---|
| uv / Poetry | ❌ 不引入（用 pip + requirements.txt） |
| 任何 ORM | ❌ 不引入 |
| 任何数据库 | ❌ 不引入（SQLite/Redis/ClickHouse 等） |
| asyncio / trio | ❌ 不引入（全同步） |
| 消息队列 | ❌ 不引入（Kafka/Redis Stream） |
| Web 框架 | ❌ 不引入（FastAPI/Flask） |
| GUI 框架 | ❌ 不引入（PySide/Tkinter） |
| Docker | ⏳ Phase 3 实盘前再引入 |

---

## 2. 设计原则（贯穿全程）

> 来源：market_research.md §4、architecture.md §1.1

| 编号 | 原则 |
|---|---|
| **PRIN-001** | 大道至简（Simple is Better） |
| **PRIN-002** | 优先级：简单 > 稳定 > 可维护 > 可验证 > 性能 > 创新 |
| **PRIN-003** | 单一职责；高内聚低耦合 |
| **PRIN-004** | DDD：领域核心纯净，不依赖基础设施 |
| **PRIN-005** | 依赖倒置：核心定义接口，基础设施实现 |
| **PRIN-006** | 可测试性优先 |
| **PRIN-007** | AI 友好：单文件 < 500 行，单函数 < 50 行 |
| **PRIN-008** | 回测与实盘统一 |
| **PRIN-009** | 可复现性优先 |
| **PRIN-010** | 自建代码 + 工具库引入（不基于开源项目二次开发） |

---

## 3. 业务规则清单（写代码时易踩坑）

> 来源：domain_model.md §5

| 编号 | 规则 |
|---|---|
| **RULE-001** | A 股买入数量必须是 100 的整数倍（1 手 = 100 股） |
| **RULE-002** | 卖出数量不能超过当前持仓 |
| **RULE-003** | 印花税仅在卖出时收取（千分之一） |
| **RULE-004** | 佣金买卖都收（万分之三） |
| **RULE-005** | 滑点：买入价 × (1+滑点)；卖出价 × (1-滑点) |
| **RULE-006** | Phase 1 不允许做空（持仓数量 ≥ 0） |
| **RULE-007** | 同一份输入数据 + 同一份策略 → 完全相同的回测结果 |
| **RULE-008** | 复权方式必须显式声明 |
| **RULE-009** | 时区统一为 Asia/Shanghai |
| **RULE-010** | 跨周期数据对齐：周线策略在决策时必须用"该周末的 K 线" |

---

## 4. 模块依赖规则

> 来源：architecture.md §5

完整依赖矩阵见 architecture.md §5。关键规则：

- `commons` 不依赖任何业务模块
- `market` 可依赖 `commons`、`storage`
- `storage` 仅依赖 `commons`
- `strategy` 可依赖 `commons`、`market`、`portfolio`（只读）
- `portfolio` 仅依赖 `commons`、`market`
- `broker` 可依赖 `commons`、`market`
- `risk` 可依赖 `commons`、`market`、`portfolio`
- `backtest` 可依赖所有领域模块（不依赖 execution / reporting）
- `reporting` 可依赖 `commons`、`portfolio`、`storage`
- `execution` 可依赖所有模块

**校验机制：** import-linter 在 CI 中强制（DEC-025）

---

## 5. 决策变更记录

> 本节用于追踪决策变更。变更时**不修改原条目**，而是在此节追加新条目，注明撤销哪条旧条目。

*（暂无变更记录）*

### DEC-007 变更：包管理迁移到 uv

- **撤销编号：** DEC-007
- **日期：** 2026-06
- **说明：** 包管理从 pip+requirements.txt 切换为 uv+pyproject.toml。项目已全面迁移到 uv 作为包管理器，使用 pyproject.toml 管理依赖。原 DEC-007 中关于 pip 单一包管理器的约束不再适用。

### DEC-008 变更：数据源扩展为双源

- **撤销编号：** DEC-008
- **日期：** 2026-06
- **说明：** 数据源从 akshare 单一源扩展为 akshare（主）+ BaoStock（备用）。akshare 作为主数据源用于行情数据和因子计算，BaoStock 作为备用数据源提高数据获取可靠性。原 DEC-008 中关于 akshare 单一数据源的约束不再适用。

### DEC-040 变更：解禁 Phase 4~6 引入的依赖

- **撤销编号：** DEC-040
- **日期：** 2026-06
- **说明：** Phase 4~6 引入了 Web UI（FastAPI + uvicorn）、ML 训练（LightGBM/XGBoost/scikit-learn）、实验管理（MLflow）、文档生成（python-docx）等依赖。原 Phase 1 约束中关于纯标准库/纯 pip 的限制已不再适用，这些依赖已写入 pyproject.toml [project.dependencies]。

---

**文档版本：** v1.0
**最后更新：** 2026-06-05
**下次审阅：** Phase 1 完成时（Sprint 8 末）
