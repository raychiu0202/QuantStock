# market_research.md
# 阶段：第一阶段 - 项目研究
# 状态：等待用户确认

> 本文档为量化交易系统项目的第一阶段产出。
> 严格遵循"你是项目总指挥.md"治理规范：调研优先、借鉴成熟方案、避免过度设计。
> 完成后**停止**，等待用户确认后再进入第二阶段（需求分析）。

---

## 0. 摘要（Executive Summary）

| 项 | 结论（一句话） |
|---|---|
| **定位** | 中型量化交易系统，分四 Phase 演进：单品种研究 → 多品种组合 → 回测/实盘统一 → AI 辅助研究 |
| **核心范式** | **事件驱动（Event-Driven）回测引擎 + 策略可插拔 + 回测与实盘统一抽象** |
| **语言/生态** | **Python 3.11+**（社区主流、AI 友好、量化生态成熟） |
| **首要借鉴对象** | **Backtrader**（事件驱动架构与 Strategy/Analyzer 抽象）+ **Qlib**（数据基础设施与 AI 工作流）+ **vn.py**（实盘网关与模块化 App 范式） |
| **明确不抄的对象** | QuantConnect/Lean（C# 体系，运维与学习成本高）；vectorbt（向量化范式，回测/实盘难统一） |
| **风险红线** | 过度设计、向量化与事件驱动混用、God Object、过早微服务化、自研一切 |

---

## 1. 当前主流量化系统分析

按"架构范式"分类，业内开源量化系统大致分四类：

### 1.1 向量化回测库（Vectorized Backtester）
**代表：** vectorbt、bt、PyAlgoTrade 部分

| 项 | 说明 |
|---|---|
| 核心思想 | 把策略表达为 NumPy/Pandas 向量运算，整条时间序列一次性计算 |
| 优点 | 极快（毫秒级跑百万 bar），适合参数寻优、蒙特卡洛、大批量因子回测 |
| 缺点 | 难以精确建模订单簿、滑点、保证金、部分成交、异步事件；与实盘执行模型差异大 |
| 适合场景 | 因子研究期、初期快速验证 alpha |
| 与本项目关系 | **仅作为后期 Phase 4 研究加速器**，不作为系统主干 |

### 1.2 事件驱动回测框架（Event-Driven Backtester）
**代表：** Backtrader、Zipline（Reloaded）、Jesse、Freqtrade

| 项 | 说明 |
|---|---|
| 核心思想 | 用 Event Queue + Strategy/Clock 驱动，逐 bar 推进，模拟真实交易时序 |
| 优点 | 回测与实盘逻辑可统一；建模精度高；可扩展性强 |
| 缺点 | 速度慢于向量化；架构复杂度更高 |
| 适合场景 | 策略验证、回测/实盘一致性要求高的生产系统 |
| 与本项目关系 | **采纳为主线架构** |

### 1.3 一体化交易平台（All-in-One Trading Platform）
**代表：** vn.py（VeighNa）、QuantConnect/Lean、QuantRocket

| 项 | 说明 |
|---|---|
| 核心思想 | 框架覆盖数据、策略、回测、实盘、风控、UI 全链路 |
| 优点 | 开箱即用、实盘网关丰富 |
| 缺点 | 体积庞大、耦合度高、自定义改造成本高 |
| 与本项目关系 | **借鉴模块化拆分思想，但拒绝整体照搬** |

### 1.4 AI 驱动研究平台（AI-Oriented Research Platform）
**代表：** Qlib（Microsoft）

| 项 | 说明 |
|---|---|
| 核心思想 | 把 ML/DL 模型训练、因子挖掘、组合优化纳入统一流水线 |
| 优点 | 数据基础设施强、AI 工作流完整 |
| 缺点 | 偏研究侧、生产交易能力薄弱；强依赖其数据格式 |
| 与本项目关系 | **Phase 4 重点参考**；Phase 1 借鉴其数据层设计 |

---

## 2. GitHub 优秀项目分析

按"调研规范"逐项展开：项目名 / GitHub 地址 / 核心特点 / 借鉴价值 / 是否适合本项目。

### 2.1 Backtrader
- **GitHub：** https://github.com/mementum/backtrader
- **Star：** ~14k+（成熟稳定，社区活跃度下降但生态庞大）
- **核心特点：**
  - 纯 Python，事件驱动架构（`Engine` + `Cerebro` + `Strategy` + `Indicator` + `Analyzer` + `Broker` + `Data Feed`）
  - Strategy 可插拔，Indicator 链式组合
  - 内置 Analyzer（Sharpe、Drawdown、TradeAnalyzer、Returns…）
  - 支持多品种、多周期、多账户
- **借鉴价值：** ★★★★★
  - 事件驱动主循环结构
  - Strategy / Indicator / Analyzer 三件套抽象
  - 回测与实盘 Broker 抽象统一
- **是否适合本项目：** **架构范式强烈推荐借鉴**，但代码不直接复用（Backtrader API 设计偏老、类型标注缺失、`lines` 索引魔法难懂）。

### 2.2 vn.py（VeighNa）
- **GitHub：** https://github.com/vnpy/vnpy
- **Star：** 25k+
- **核心特点：**
  - 国内最大量化社区，主打中国期货/股票实盘
  - 事件驱动核心引擎 + 插件式 App（CTA策略、价差、期权、组合、CTA回测…）
  - Gateway 层封装 CTP / IB / 数字货币等多类接口
- **借鉴价值：** ★★★★☆
  - **Gateway/Broker 抽象**——如何把不同交易所差异屏蔽
  - **EventEngine 模式**——publish/subscribe 事件总线
  - **插件式 App 注册机制**——"策略可插拔"的最佳落地参考
- **是否适合本项目：** **借鉴架构思想**，特别是 Gateway 与 EventEngine；不建议直接引入代码（vn.py 体量大、中文文档为主、强依赖其生态）。

### 2.3 Qlib（Microsoft）
- **GitHub：** https://github.com/microsoft/qlib
- **Star：** 16k+
- **核心特点：**
  - AI 优先：内置 LightGBM、Transformer、GRU、强化学习等模型模板
  - 高性能数据层（Qlib Data，二进制列式存储，针对时序快速切片）
  - 标准化 ML 工作流：Data Handler → Factor → Model → Strategy → Portfolio → Backtest
- **借鉴价值：** ★★★★☆
  - **数据层设计**——时序数据的快速检索 API
  - **工作流可组合**——每一步都是可替换组件
  - **AI 友好的目录结构**——模型、因子、数据清晰分层
- **是否适合本项目：** **Phase 4 重点参考**；Phase 1 借鉴数据层目录组织。

### 2.4 QuantConnect Lean
- **GitHub：** https://github.com/QuantConnect/Lean
- **Star：** 9k+
- **核心特点：**
  - C# 事件驱动引擎（也支持 Python/C# 写策略）
  - 工业级回测/实盘一致性、海量 Brokerage 支持
  - 跨平台（Docker 优先）
- **借鉴价值：** ★★☆☆☆
  - 回测/实盘统一的理念值得学习
  - 但 C#/.NET 体系对 Python 项目帮助有限
- **是否适合本项目：** **不适合直接借鉴**。AI 友好性、运维成本、与 Python 生态契合度都不占优。

### 2.5 Zipline Reloaded
- **GitHub：** https://github.com/stefan-jansen/zipline-reloaded
- **Star：** 1.7k+
- **核心特点：**
  - Quantopian 遗产，事件驱动回测引擎
  - 与 Pyfolio / Alphalens / Empyrical 三件套深度集成
  - "Batteries Included"——内置统计、滑点、佣金模型
- **借鉴价值：** ★★★☆☆
  - **绩效分析生态**：Pyfolio（绩效报告）+ Alphalens（因子分析）+ Empyrical（指标）这套组合，是事实标准
- **是否适合本项目：** **引擎本体不借鉴**（维护节奏慢、架构耦合 Pandas 特定版本）；**绩效分析工具链 Phase 3 之后引入**。

### 2.6 Freqtrade
- **GitHub：** https://github.com/freqtrade/freqtrade
- **Star：** 30k+
- **核心特点：**
  - 主打加密货币，Python 编写
  - Strategy 类可插拔；内置 FreqAI 模块支持 ML
  - Telegram/Web UI/REST API 三种交互方式
  - Docker 一键部署
- **借鉴价值：** ★★☆☆☆
  - Strategy 类可插拔的设计模式可参考
  - 但强加密货币场景，期货/股票场景适配成本高
- **是否适合本项目：** **不直接借鉴**。

### 2.7 vectorbt
- **GitHub：** https://github.com/polakowo/vectorbt
- **Star：** 4k+
- **核心特点：**
  - 极致向量化回测，支持 GPU 加速
  - 一次跑海量参数组合
  - 集成 QuantStats 做绩效报告
- **借鉴价值：** ★★☆☆☆
  - 作为"研究期加速器"很有价值
- **是否适合本项目：** **Phase 1~3 不引入**；Phase 4（AI 辅助研究）可选作研究侧加速工具，但不进入主干代码。

### 2.8 Jesse
- **GitHub：** https://github.com/jesse-ai/jesse
- **Star：** 6k+
- **核心特点：**
  - 加密货币专用，事件驱动
  - API 简洁、内置优化器
- **借鉴价值：** ★★☆☆☆
  - API 设计风格比 Backtrader 更现代，可作为"如何让 Strategy API 更友好"的对照参考
- **是否适合本项目：** **仅作 API 风格参考**。

### 2.9 其他值得关注
| 项目 | GitHub | 用途 |
|---|---|---|
| **Pyfolio Reloaded** | https://github.com/stefan-jansen/pyfolio-reloaded | 绩效分析（基于 Zipline 生态） |
| **Alphalens Reloaded** | https://github.com/stefan-jansen/alphalens-reloaded | 因子收益分析 |
| **Empyrical Reloaded** | https://github.com/stefan-jansen/empyrical-reloaded | 风险/绩效指标库 |
| **QuantStats** | https://github.com/ranaroussi/quantstats | 一行出报告（轻量） |
| **CCXT** | https://github.com/ccxt/ccxt | 加密货币统一交易所接口（如未来涉足） |
| **akshare / tushare** | https://github.com/akfamily/akshare | 国内股票/期货数据源 |
| **qlib-data** 与 **yfinance** | — | 数据源补充 |
| **PettingZoo / Gym** | — | Phase 4 强化学习环境备选 |

---

## 3. 适合借鉴的架构

综合上述调研，本项目的**目标架构骨架**建议如下（具体在第四阶段 architecture.md 详化）：

### 3.1 范式选择：纯事件驱动（不混用向量化）
**理由：** 回测/实盘统一是项目目标；混用两种范式会带来两套语义、两套 bug。

### 3.2 分层思想（参考 DDD + vn.py 插件化 + Qlib 数据层）
```
┌──────────────────────────────────────────────────┐
│  应用层  (CLI / Notebook / Web UI / Future: API)  │
├──────────────────────────────────────────────────┤
│  Research / Reporting  (因子分析 / 绩效报告)      │
├──────────────────────────────────────────────────┤
│  Strategy Layer  (策略可插拔 + Indicator)         │
├──────────────────────────────────────────────────┤
│  Domain Core  (MarketData / Signal / Order /     │
│                Trade / Position / Portfolio)     │
├──────────────────────────────────────────────────┤
│  Execution Layer  (Broker Gateway / Risk /       │
│                    Portfolio Manager)            │
├──────────────────────────────────────────────────┤
│  Engine  (Event Loop / Clock / Backtest / Live)  │
├──────────────────────────────────────────────────┤
│  Data Layer  (Storage / Loader / Cache /         │
│               Datafeed Gateway)                  │
├──────────────────────────────────────────────────┤
│  Infrastructure  (Logging / Config / IoC / Time) │
└──────────────────────────────────────────────────┘
```

### 3.3 核心借鉴点速查表

| 借鉴对象 | 借鉴内容 | 不借鉴 |
|---|---|---|
| Backtrader | 事件循环、Strategy/Indicator/Analyzer 三件套、Broker 抽象 | `lines` 索引魔法、过度复杂的 Indicator 链 |
| vn.py | EventEngine、Gateway、App 插件注册 | 体量、UI、对 vn.py 生态的强依赖 |
| Qlib | 数据层目录组织、ML 工作流分阶段、组件可替换 | 二进制数据格式（自重过大）、强耦合的研究 DSL |
| Zipline + Pyfolio | Pyfolio/Alphalens/Empyrical 绩效分析链 | Zipline 引擎本体 |
| Lean | 回测/实盘统一抽象的理念 | C#/.NET 技术栈 |

---

## 4. 应避免的问题

### 4.1 架构层面
| # | 反模式 | 后果 | 对策 |
|---|---|---|---|
| A1 | **过早微服务化** | 复杂度爆炸，单人/小团队无法迭代 | Phase 1~3 单体 + 清晰模块边界；只有 Phase 4 视情况才考虑拆服务 |
| A2 | **向量化与事件驱动混用** | 两套语义、回测/实盘难统一 | 主干只用事件驱动；研究加速单独通道 |
| A3 | **God Object / God Engine** | 难测试、难扩展 | 严格 DDD 边界，单类职责 |
| A4 | **策略与框架耦合** | 策略不可复用 | 策略只依赖 Domain Core 接口，不依赖 Engine 内部 |
| A5 | **回测与实盘代码分叉** | "回测能跑、实盘爆炸" | 同一份 Strategy 代码，通过 Environment 切换 |
| A6 | **自研一切** | 永远在做基础设施 | 数据存储、报告、指标等优先用成熟库 |

### 4.2 数据层面
| # | 反模式 | 后策 |
|---|---|---|
| B1 | 把行情存 MySQL/PostgreSQL 当主存 | 选列式存储（Parquet 主，必要时 Arctic/ClickHouse） |
| B2 | 没有数据质量校验 | 数据入库必须有完整性/异常校验层 |
| B3 | 复权/分红处理不显式 | 显式复权字段，调整事件留痕 |

### 4.3 工程层面
| # | 反模式 | 对策 |
|---|---|---|
| C1 | 缺类型标注 | 强制 `mypy --strict`（核心域）|
| C2 | 没有契约测试 | Domain Core 接口必须有 contract test |
| C3 | 全局可变状态 | 依赖注入 / dataclass + frozen |
| C4 | 时间到处 `datetime.now()` | 显式 `Clock` 抽象，回测注入虚拟时钟 |
| C5 | 配置散落 | 集中配置（pydantic-settings / Hydra） |

### 4.4 AI 协作层面（针对本项目"AI 友好"目标）
| # | 反模式 | 对策 |
|---|---|---|
| D1 | 单文件 >500 行 | 强制拆分（治理文档已规定）|
| D2 | 隐式约定 | 文档化（context/、decision_log.md）|
| D3 | 测试与实现距离过远 | TDD：spec → test → impl |
| D4 | 多个模块同时开发 | 一次只一个 Task（治理文档已规定）|

---

## 5. 推荐技术栈

> 原则：成熟、社区主流、被广泛验证、与"AI 友好"契合。
> 任何引入都需在第三/四阶段最终确认，本阶段为**建议候选**。

### 5.1 语言与运行时
| 项 | 推荐 | 备选 | 理由 |
|---|---|---|---|
| 语言 | **Python 3.11+** | — | 量化生态、AI 生态、社区主流 |
| 包管理 | **uv** 或 **Poetry** | pip + requirements | uv 速度快、Poetry 文档成熟；二选一 |
| Python 环境隔离 | **venv** 或 **conda**（涉及底层 C 依赖时） | — | 简单优先 |

### 5.2 核心域与基础设施
| 关注点 | 候选 | 选择倾向 |
|---|---|---|
| 类型/数据校验 | **pydantic v2** | 强类型、性能好、AI 友好 |
| 数据类 | **dataclasses** 或 pydantic | Domain Core 倾向 dataclasses（无外部依赖）|
| 日期时间 | **pandas + pytz** 或 **Pydantic Time** | 显式时区，禁止 naive datetime |
| 事件总线 | 自研轻量（参考 vn.py EventEngine） | 不引入框架 |
| 依赖注入 | **dependency-injector** 或 手写 | 倾向"简单手写 + dataclass" |
| 配置 | **pydantic-settings** | 类型安全、与 pydantic 一致 |
| 日志 | **loguru** 或 标准 logging | loguru 上手快、信息丰富 |
| 测试 | **pytest** + **pytest-mock** | 社区标准 |

### 5.3 数据层
| 关注点 | 候选 | 说明 |
|---|---|---|
| 数据格式 | **Parquet**（pyarrow） | 列式、压缩比好、pandas 原生支持 |
| 元数据索引 | SQLite 或 DuckDB | DuckDB 可直接查 Parquet，研究期友好 |
| 时序数据（高频） | **Arctic** 或 **HDF5**（仅当 Parquet 不够用时） | Phase 1~2 不需要 |
| 数据源-国内 | **akshare / tushare** | 国内股票/期货 |
| 数据源-加密 | **CCXT** | 加密货币统一接口 |
| 数据源-美股 | **yfinance**（研究用）| 实盘需换正式数据源 |

### 5.4 研究与报告层
| 关注点 | 候选 | 引入时机 |
|---|---|---|
| DataFrame | **pandas** | 立即 |
| 数值计算 | **NumPy** | 立即 |
| 因子分析 | **Alphalens (Reloaded)** | Phase 3 之后 |
| 绩效报告 | **QuantStats**（轻量起步），后期 **Pyfolio** | Phase 3 |
| 可视化 | **plotly**（交互）+ **matplotlib**（静态） | 视场景 |

### 5.5 AI / ML 层（Phase 4 才落地）
| 关注点 | 候选 |
|---|---|
| ML 框架 | scikit-learn, LightGBM |
| DL 框架 | PyTorch（社区主流）|
| 工作流参考 | Qlib 的 DataHandler → Model → Portfolio 流水线 |
| 实验跟踪 | MLflow 或 Weights & Biases |

### 5.6 工程工具链
| 关注点 | 候选 |
|---|---|
| Lint/Format | **ruff**（替代 flake8/isort/black，速度极快）|
| 类型检查 | **mypy**（核心域 strict）|
| 提交钩子 | **pre-commit** |
| CI | GitHub Actions |
| 文档 | **MkDocs Material** 或 Docusaurus |
| 容器化 | Docker（仅实盘部署阶段引入）|

### 5.7 明确不引入（避免过早引入）
| 项 | 暂不引入理由 |
|---|---|
| Kafka / Redis Stream 等消息中间件 | 单机事件总线够用 |
| Kubernetes | 单体能跑就不上 |
| gRPC / Thrift | 单进程内调用 |
| SQLAlchemy ORM | 行情数据不需要关系型 ORM |
| Celery / 分布式任务 | 研究阶段串行足够 |
| 自研 IDE/UI | 用 Jupyter + CLI 即可 |

---

## 6. 关键决策（已确认 ✅）

> 以下决策由用户在 2026-06-02 确认，作为后续阶段的硬约束。

| # | 决策项 | 已确认选择 | 对后续阶段的具体影响 |
|---|---|---|---|
| Q1 | **目标市场** | **A 股**（中国沪深交易所股票/期货） | 数据源聚焦国内；Broker 网关延后；不引入美股/加密货币相关依赖 |
| Q2 | **数据频率** | **日线 / 周线** | 存储用 Parquet 文件即可，**不引入任何数据库**；性能要求极低；不处理 Tick/订单簿 |
| Q3 | **Phase 1 资产数** | **单品种** | Phase 1 不实现 Portfolio 聚合逻辑；Position 单一即可；Phase 2 再扩展 |
| Q4 | **实盘交易** | **目前只回测**（Phase 1~3 全程无实盘） | 不引入券商接口、不引入加密货币交易所 SDK、不引入网络/安全/实盘风控模块；Broker 模块在 Phase 1 仅作"模拟 Broker"接口存在 |
| Q5 | **AI 深度** | **大道至简**（轻量 ML 可选，不做 RL/LLM） | Phase 4 不做强化学习与 LLM；最多引入 LightGBM 做因子；Phase 4 改为"可选研究工具"而非必做 |
| Q6 | **运行平台** | **跨平台**（macOS + Linux + Windows） | 依赖选型保守：避开 fork-heavy 库、避开仅 Linux 的库；优先纯 Python 实现 |
| Q7 | **包管理** | **pip + requirements.txt** | 不引入 uv / Poetry；requirements.txt 锁版本（pip freeze） |
| Q8 | **数据源账号** | **暂无 → 使用 akshare（免费）** | Phase 1 数据源锁定 akshare；后续如需付费数据再升级；不引入 tushare pro（需积分/付费） |

### 6.1 由上述决策派生的工程约束

1. **存储方案**：Phase 1 仅用 **Parquet 文件 + 目录约定**，绝对不引入数据库。
2. **数据源**：Phase 1 仅用 **akshare**；数据下载与缓存作为第一个开发任务。
3. **回测引擎**：Phase 1 实现最小事件驱动循环（Daily Bar 推进），不做日内/分钟级。
4. **策略接口**：Phase 1 仅支持单品种策略；多品种接口在 Phase 2 设计但 Phase 1 不实现。
5. **Broker**：Phase 1 仅实现 `SimulatedBroker`（模拟成交，固定滑点/佣金）；实盘 Broker 接口在 Phase 3 末或 Phase 4 才设计。
6. **绩效报告**：Phase 1 引入 **QuantStats**（一行出报告，最轻量）；Pyfolio/Alphalens 延后。
7. **AI/ML**：Phase 4 **降级为"可选"**；核心系统不强依赖任何 ML 库。
8. **跨平台**：所有依赖必须 Windows 兼容；CI 至少在 macOS + Linux 双平台跑（Windows 视情况）。

---

## 7. 第一阶段产出总结

✅ 已完成：
1. 当前主流量化系统分类与四类范式分析
2. 9 个主流 GitHub 项目逐项评估（含借鉴价值评分）
3. 推荐架构骨架（事件驱动 + DDD 分层 + 插件化策略）
4. 列出 4 大类共 18 个反模式与对策
5. 候选技术栈（含"暂不引入"清单）
6. **8 个关键决策项已全部由用户确认并固化为工程约束**（见第 6 节）

⏸️ **本阶段停止点**：本文档已完成并固化用户决策。

🚦 **下一步等待用户操作**：
- 请最终确认 `market_research.md` 第 6 节"已确认决策"无误
- 给出指令"**进入第二阶段**"，我将开始撰写 `prd.md`（需求分析）

---

## 参考资料（关键引用）

- [Backtrader 官网](https://www.backtrader.com/) · [GitHub](https://github.com/mementum/backtrader)
- [vn.py GitHub](https://github.com/vnpy/vnpy) · [vnpy 官方社区](https://www.vnpy.com/)
- [Qlib GitHub](https://github.com/microsoft/qlib) · [Qlib Docs](https://qlib.readthedocs.io/)
- [QuantConnect Lean GitHub](https://github.com/QuantConnect/Lean) · [Lean.io](https://www.lean.io/)
- [Zipline Reloaded GitHub](https://github.com/stefan-jansen/zipline-reloaded)
- [Freqtrade GitHub](https://github.com/freqtrade/freqtrade)
- [vectorbt GitHub](https://github.com/polakowo/vectorbt) · [vectorbt.pro](https://vectorbt.pro/)
- [Jesse GitHub](https://github.com/jesse-ai/jesse)
- [awesome-quant](https://github.com/wilsonfreitas/awesome-quant)
- [awesome-systematic-trading](https://github.com/paperswithbacktest/awesome-systematic-trading)
- [A Modular Architecture for Systematic Quantitative Trading Systems](https://hiya31.medium.com/a-modular-architecture-for-systematic-quantitative-trading-systems-2a8d46463570)
- [Quant Trading Systems: Architecture & Infrastructure](https://mbrenndoerfer.com/writing/quant-trading-system-architecture-infrastructure)
- [Backtrader vs VnPy vs Qlib (2026)](https://dev.to/linou518/backtrader-vs-vnpy-vs-qlib-a-deep-comparison-of-python-quant-backtesting-frameworks-2026-3gjl)

---

**文档版本：** v1.0  
**生成时间：** 2026-06-02  
**下一阶段：** 第二阶段 - 需求分析（产出 prd.md，**待用户确认 Q1~Q8 后启动**）
