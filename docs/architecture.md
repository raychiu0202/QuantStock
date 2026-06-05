# architecture.md — 架构设计文档
# 状态：✅ 已确认（Phase 1~6 全部完成，本文档持续更新）

> 本文档把领域模型"落到"具体的 Python 包结构上：定义模块、模块边界、调用规则、目录组织。
> 不写代码，但写"代码长什么样、放在哪里、怎么互相调用"。
> 完成后**停止**，等待用户确认后再进入第五阶段（开发路线图）。

---

> 专业术语请查阅 [术语与知识库](glossary.md)。

---

## 1. 架构总览

### 1.1 设计原则（优先级从高到低）

| # | 原则 | 在本项目怎么体现 |
|---|---|---|
| **P1** | **结果可评估（最高优先级）** | 系统必须能对回测结果做多维度评估：**准确性**（计算有没有算错）、**合理性**（结果是否合乎逻辑）、**策略价值**（策略是否有实战意义）。所有模块设计必须支持这三个维度的评估，保留持续优化空间 |
| **P2** | **简单优先（大道至简）** | 不引入消息队列、不引入数据库、不引入 ORM、不引入 Web 框架 |
| **P3** | **DDD：领域核心纯净** | `domain/` 目录不依赖任何外部库（除 pandas/numpy/pydantic 这类工具库） |
| **P4** | **依赖倒置** | 领域核心定义接口，基础设施实现接口 |
| **P5** | **单一职责** | 一个模块只做一件事，一个类只做一件事 |
| **P6** | **可测试性** | 任何类都可以脱离文件/网络/数据库独立测试 |
| **P7** | **AI 友好** | 单文件 < 500 行；命名见名知意；模块边界清晰 |
| **P8** | **回测与实盘统一** | Strategy / RiskManager / Portfolio 等核心组件对回测与实盘完全无感 |

### 1.2 三层架构（受六边形架构启发）

```
                    ┌─────────────────────────────────────┐
   应用层            │  CLI / Jupyter Notebook             │   ← 用户直接接触
   (Application)     │  Application Services              │
                    └─────────────────────────────────────┘
                                    │ 调用
                                    ▼
                    ┌─────────────────────────────────────┐
   领域层            │  Domain Core (纯净)                │   ← 业务核心
   (Domain)         │  MarketData / Order / Position /   │
                    │  Strategy / BacktestEngine ...     │
                    └─────────────────────────────────────┘
                                    │ 依赖接口
                                    ▼
                    ┌─────────────────────────────────────┐
   基础设施层        │  Adapters (实现接口)                │   ← 跟外部世界打交道
   (Infrastructure) │  AkshareDataLoader / ParquetStore │
                    │  SimulatedBroker / QuantStatsReporter│
                    │  LoguruLogger / SystemClock        │
                    └─────────────────────────────────────┘
```

**规则：**
- ✅ 上层调用下层
- ✅ 领域层定义接口，基础设施层实现
- ❌ 下层不能调上层
- ❌ 领域层不能 import 基础设施层（违反就触发循环依赖或污染）

---

## 2. 模块划分（14 个一级模块）

> Phase 1 设计 10 个模块，Phase 2~6 陆续新增 `factor` / `ml` / `market.universe` / `web` 4 个模块。

| # | 模块 | 一句话职责 | Phase |
|---|---|---|---|
| 1 | **`commons`** | 横切关注点：Clock / Logger / Config / 类型定义 | P1 |
| 2 | **`market`** | 行情数据：下载、加载、表达 | P1 |
| 3 | **`storage`** | 数据持久化：Parquet 文件读写 | P1 |
| 4 | **`strategy`** | 策略基类 + 内置策略 + 指标 | P1 |
| 5 | **`portfolio`** | 账户总账：现金、持仓、权益 | P1 |
| 6 | **`broker`** | 撮合器：接收订单、模拟/真实成交 | P1 |
| 7 | **`risk`** | 风控：信号 → 订单的安检 | P1 |
| 8 | **`backtest`** | 回测引擎：事件循环驱动 + 截面轮动 | P1 |
| 9 | **`reporting`** | 绩效报告：QuantStats 集成 | P1 |
| 10 | **`execution`** | 应用层服务：CLI + 组装 + 编排 | P1 |
| 11 | **`factor`** | 因子计算引擎 + 14 个 A 股因子 + 因子分析（IC/分层/相关性） | P4 |
| 12 | **`ml`** | LightGBM/XGBoost 训练/预测 + 截面选股 + 实验追踪 | P4 |
| 13 | **`market.universe`** | 股票池管理：HS300/ZZ500 成分获取 + 面板数据构建 | P5 |
| 14 | **`web`** | FastAPI 极简 Web 界面：回测/因子/ML/数据管理 | P6 |

---

## 3. 模块详细定义

> 每个模块的卡片包含：**职责 / 对外 API（公开类与函数）/ 依赖（可以 import 谁）/ 不做的事 / 目录结构 / Phase 1 关键文件**。

### 3.1 `market` — 行情数据

**职责：** 表达"市场上的一根 K 线"，从 akshare 下载，从本地加载。

**对外 API：**
```python
from qs.market import MarketData, DataFeed, AkshareDataLoader, Timeframe
```

| 公开符号 | 说明 |
|---|---|
| `MarketData` | 不可变 K 线对象（frozen dataclass） |
| `Timeframe` | 枚举：`Day` / `Week` |
| `DataFeed` | 抽象基类，迭代器接口 |
| `ParquetDataFeed` | 从 Parquet 文件读取的实现 |
| `AkshareDataLoader` | 从 akshare 下载原始数据 + 复权因子 |

**依赖规则：**
- ✅ 可依赖：`commons`、`storage`（用于读 Parquet）
- ❌ 不可依赖：`strategy` / `portfolio` / `broker` / `backtest`

**不做的事：**
- ❌ 不做策略决策
- ❌ 不做指标计算
- ❌ 不下载期货数据（Phase 1 仅股票 + ETF）

**目录结构：**
```
qs/market/
├── __init__.py              # 公开 API
├── types.py                 # MarketData, Timeframe
├── feed.py                  # DataFeed 抽象 + ParquetDataFeed
└── loaders/
    ├── __init__.py
    └── akshare_loader.py    # AkshareDataLoader
```

---

### 3.2 `storage` — 持久化

**职责：** Parquet 文件读写、目录约定、数据校验。

**对外 API：**
```python
from qs.storage import ParquetStore, DataValidator
```

| 公开符号 | 说明 |
|---|---|
| `ParquetStore` | 写入/读取 Parquet 文件，封装 pyarrow |
| `DataValidator` | 数据完整性校验（空值、价格异常、缺日） |
| `StoragePath` | 路径约定工具类（统一目录结构） |

**依赖规则：**
- ✅ 可依赖：`commons`
- ❌ 不可依赖：任何业务模块

**不做的事：**
- ❌ 不做策略相关的事
- ❌ 不做数据库（Phase 1 不需要）

**目录结构：**
```
qs/storage/
├── __init__.py
├── parquet_store.py         # ParquetStore
├── validator.py             # DataValidator
└── paths.py                 # StoragePath 路径约定
```

---

### 3.3 `strategy` — 策略与指标

**职责：** 策略基类 + 内置技术指标 + 演示策略。

**对外 API：**
```python
from qs.strategy import Strategy, Indicator
from qs.strategy.indicators import SMA, EMA, RSI, MACD
from qs.strategy.builtin import MACrossStrategy
```

| 公开符号 | 说明 |
|---|---|
| `Strategy` | 抽象基类，用户继承它写策略 |
| `Indicator` | 抽象基类，所有指标继承它 |
| `SMA / EMA / RSI / MACD` | Phase 1 内置指标 |
| `MACrossStrategy` | 演示策略（双均线交叉） |

**依赖规则：**
- ✅ 可依赖：`commons`、`market`（读 MarketData）、`portfolio`（只读 PortfolioView）
- ❌ 不可依赖：`broker` / `execution` / `backtest` / `risk`

**不做的事：**
- ❌ 不直接调用 Broker（必须通过 Signal 出去）
- ❌ 不修改 Portfolio（只能读 PortfolioView）
- ❌ 不读文件（数据由 DataFeed 注入）

**目录结构：**
```
qs/strategy/
├── __init__.py
├── base.py                  # Strategy 抽象基类
├── indicators/
│   ├── __init__.py
│   ├── base.py              # Indicator 抽象基类
│   ├── sma.py
│   ├── ema.py
│   ├── rsi.py
│   └── macd.py
└── builtin/
    ├── __init__.py
    └── ma_cross.py          # MACrossStrategy
```

---

### 3.4 `portfolio` — 账户总账

**职责：** 现金、持仓、权益快照、交易日志。

**对外 API：**
```python
from qs.portfolio import Portfolio, Position, PortfolioView, EquitySnapshot
```

| 公开符号 | 说明 |
|---|---|
| `Portfolio` | 账户聚合根（现金 + 多个 Position） |
| `Position` | 单标的持仓 |
| `PortfolioView` | 只读视图（给策略用） |
| `EquitySnapshot` | 某时刻的权益快照 |

**依赖规则：**
- ✅ 可依赖：`commons`、`market`（用 symbol 标识）
- ❌ 不可依赖：`strategy` / `broker` / `risk` / `backtest` / `execution`

**不做的事：**
- ❌ 不做决策（Strategy 的事）
- ❌ 不算绩效指标（Reporter 的事）
- ❌ 不持久化自己（Phase 1 内存对象即可）

**目录结构：**
```
qs/portfolio/
├── __init__.py
├── position.py              # Position
├── portfolio.py             # Portfolio 聚合根
├── view.py                  # PortfolioView 只读视图
└── snapshot.py              # EquitySnapshot
```

---

### 3.5 `broker` — 撮合器

**职责：** 接收订单、模拟（或真实）成交、回报 Trade。

**对外 API：**
```python
from qs.broker import Broker, SimulatedBroker, SlippageModel
```

| 公开符号 | 说明 |
|---|---|
| `Broker` | 抽象基类（Protocol） |
| `SimulatedBroker` | Phase 1 唯一实现：用收盘价 + 滑点模拟 |
| `SlippageModel` | 抽象基类；`FixedSlippage(0.001)` 是默认实现 |

**依赖规则：**
- ✅ 可依赖：`commons`、`market`（取价格）、`portfolio`（理论上不该改 portfolio，只产 Trade）
- ❌ 不可依赖：`strategy` / `risk` / `backtest` / `execution`

**不做的事：**
- ❌ 不做风控（RiskManager 的事）
- ❌ 不直接改 Position（产出 Trade，由 Portfolio 自己应用）

**目录结构：**
```
qs/broker/
├── __init__.py
├── base.py                  # Broker 抽象基类
├── simulated.py             # SimulatedBroker
├── slippage.py              # SlippageModel + FixedSlippage
└── fees.py                  # 佣金、印花税模型
```

---

### 3.6 `risk` — 风控

**职责：** Signal → Order 之间的安检。

**对外 API：**
```python
from qs.risk import RiskManager, BasicRiskManager, RiskRules
```

| 公开符号 | 说明 |
|---|---|
| `RiskManager` | 抽象基类 |
| `BasicRiskManager` | Phase 1 实现：含 5 条基础规则 |
| `RiskRules` | 规则配置 dataclass（仓位上限、单日止损、最大回撤等） |

**依赖规则：**
- ✅ 可依赖：`commons`、`market`、`portfolio`（读当前状态做检查）
- ❌ 不可依赖：`strategy` / `broker` / `backtest` / `execution`

**不做的事：**
- ❌ 不自己改仓位（拒绝就返回 None，不强制平仓——强制平仓是策略自己写或 Phase 2 加）

**目录结构：**
```
qs/risk/
├── __init__.py
├── base.py                  # RiskManager 抽象
├── basic.py                 # BasicRiskManager
└── rules.py                 # RiskRules 配置
```

---

### 3.7 `backtest` — 回测引擎

**职责：** 事件循环：按时间顺序推进 Bar，协调所有组件。**回测完成后对结果做多维度评估**（准确性、合理性、策略价值），产出 BacktestResult 含评估诊断。

**对外 API：**
```python
from qs.backtest import BacktestEngine, BacktestConfig, BacktestResult, validate_backtest
```

| 公开符号 | 说明 |
|---|---|
| `BacktestEngine` | 主引擎；`run()` / `step()` |
| `BacktestConfig` | 配置：data_feed、strategy、risk_manager、broker、portfolio、clock |
| `BacktestResult` | 结果容器：portfolio、评估诊断、元数据 |
| `validate_backtest` | 结果评估器：准确性（计算是否正确）、合理性（结果是否合逻辑）、策略价值（策略是否值得用） |

**评估维度说明：**
- **准确性（Accuracy）**：现金不能为负、权益不能为零、回撤不超过100%、成交价为正、持仓量非负等硬约束。违反说明系统有 bug。
- **合理性（Reasonableness）**：胜率极端、盈亏比为零、交易频率异常、风险收益比失衡等健康诊断。帮助判断结果是否可信。
- **策略价值（Strategy Value）**：策略是否具有实战意义。**保留持续优化空间**，初始版本可包含基准收益对比等基本指标，后续迭代逐步增强。

**依赖规则：**
- ✅ 可依赖：所有领域模块（`market` / `strategy` / `portfolio` / `broker` / `risk` / `commons`）
- ❌ 不可依赖：`execution`（execution 调 backtest，不是反过来）、`reporting`（引擎只产 BacktestResult，报告由 execution 调 reporting）

**不做的事：**
- ❌ 不做决策、不做撮合、不做风控——**只协调**
- ❌ 评估不替代用户判断——评估是辅助，最终决策权在用户

**目录结构：**
```
qs/backtest/
├── __init__.py
├── engine.py                # BacktestEngine
├── types.py                 # BacktestConfig + BacktestResult
└── validator.py             # 结果评估器（准确性 + 合理性 + 策略价值）
```

---

### 3.8 `reporting` — 绩效报告

**职责：** 把 BacktestResult 转成 HTML + CSV。

**对外 API：**
```python
from qs.reporting import Reporter, QuantStatsReporter
```

| 公开符号 | 说明 |
|---|---|
| `Reporter` | 抽象基类 |
| `QuantStatsReporter` | 基于 QuantStats 的实现 |

**依赖规则：**
- ✅ 可依赖：`commons`、`portfolio`（读权益曲线和交易日志）、`storage`（写报告文件）
- ❌ 不可依赖：策略 / 引擎 / 风控 / Broker

**不做的事：**
- ❌ 不算指标（QuantStats 算）
- ❌ 不做可视化（QuantStats 出图）

**目录结构：**
```
qs/reporting/
├── __init__.py
├── base.py                  # Reporter 抽象
├── quantstats_reporter.py   # QuantStatsReporter
└── formatters.py            # CSV 输出格式化器
```

---

### 3.9 `execution` — 应用层服务

**职责：** 用户入口。把所有组件装配起来，跑一次完整的回测流程。CLI 与 Notebook 都通过它。

**对外 API：**
```python
from qs.execution import run_backtest, BacktestRunner
```

| 公开符号 | 说明 |
|---|---|
| `run_backtest(...)` | 一站式函数：参数 → 组件装配 → 引擎跑 → 出报告 |
| `BacktestRunner` | 流式构建器（Builder 模式），便于 Notebook 调参 |
| `cli` 子包 | 命令行入口（python -m qs ...） |

**依赖规则：**
- ✅ 可依赖：**所有模块**（这是它的工作——组装）
- ❌ 任何模块都不能反过来依赖它

**不做的事：**
- ❌ 不实现业务逻辑（只组装）
- ❌ 不算指标、不做撮合

**目录结构：**
```
qs/execution/
├── __init__.py
├── runner.py                # run_backtest + BacktestRunner
└── cli/
    ├── __init__.py
    ├── main.py              # CLI 入口
    ├── download_cmd.py      # qs download ...
    └── backtest_cmd.py      # qs run-backtest ...
```

---

### 3.10 `commons` — 横切关注点

**职责：** 工具型代码：Clock、Logger、Config、共享类型（Money、Percentage 等）。

**对外 API：**
```python
from qs.commons import Clock, SystemClock, SimulatedClock, get_logger, Settings
```

| 公开符号 | 说明 |
|---|---|
| `Clock` | 抽象基类 |
| `SystemClock` | 真实时钟（实盘用） |
| `SimulatedClock` | 模拟时钟（回测用） |
| `get_logger(name)` | 日志工厂（基于 loguru） |
| `Settings` | 全局配置（基于 pydantic-settings） |

**依赖规则：**
- ✅ 可依赖：标准库、loguru、pydantic
- ❌ 不可依赖：任何业务模块

**目录结构：**
```
qs/commons/
├── __init__.py
├── clock.py                 # Clock + 实现
├── logging.py               # get_logger
├── config.py                # Settings
└── types.py                 # Money, Percentage, Symbol 等共享类型
```

---

## 4. 完整目录结构

```
quantitative/                          # 项目根目录
├── pyproject.toml                     # 项目元信息（uv + PEP 621）
├── uv.lock                            # uv 依赖锁定
├── README.md                          # 入门文档
├── Makefile                           # make dev / make test 等便捷命令
│
├── docs/                              # 设计文档
│   ├── vision.md                      ✅
│   ├── prd.md                         ✅
│   ├── domain_model.md                ✅
│   ├── architecture.md                ✅ (本文件)
│   ├── roadmap.md                     ✅
│   ├── generate_manual.py             ✅ Word 用户手册生成器
│   └── screenshots/                   ✅ 手册截图
│
├── context/                           # 工作上下文
│   ├── current_sprint.md              ✅
│   ├── decision_log.md                ✅
│   └── ...
│
├── data/                              # 数据存储（git ignore）
│   ├── raw/                           # akshare/BaoStock 原始下载
│   ├── factors/                       # 因子指标数据
│   ├── models/                        # ML 模型文件
│   └── reports/                       # 回测报告输出
│
├── qs/                                # 主包（所有代码在这里）
│   ├── __init__.py                    # 暴露版本号和顶层 API
│   ├── __main__.py                    # python -m qs ... 入口
│   │
│   ├── commons/                       # 横切关注点
│   │   ├── __init__.py
│   │   ├── clock.py
│   │   ├── logging.py
│   │   ├── config.py
│   │   ├── signal.py
│   │   └── types.py
│   │
│   ├── market/                        # 行情数据
│   │   ├── __init__.py
│   │   ├── types.py                   # MarketData, Timeframe
│   │   ├── feed.py                    # DataFeed + ParquetDataFeed
│   │   ├── live_feed.py               # 实时行情（BaoStock）
│   │   ├── multi_feed.py              # 多股数据面板
│   │   ├── universe.py                # 股票池（HS300/ZZ500）
│   │   ├── batch_loader.py            # 批量下载器
│   │   ├── screener.py                # 条件选股
│   │   ├── sector.py                  # 行业分类
│   │   └── loaders/
│   │       ├── __init__.py
│   │       ├── akshare_loader.py      # akshare 数据源（主）
│   │       └── baostock_loader.py     # BaoStock 数据源（备用）
│   │
│   ├── storage/                       # 持久化
│   │   ├── __init__.py
│   │   ├── parquet_store.py
│   │   ├── validator.py
│   │   └── paths.py
│   │
│   ├── strategy/                      # 策略
│   │   ├── __init__.py
│   │   ├── base.py                    # Strategy 抽象基类
│   │   ├── portfolio_strategy.py      # 组合策略基类
│   │   ├── indicators/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── sma.py
│   │   │   ├── ema.py
│   │   │   ├── rsi.py
│   │   │   ├── atr.py
│   │   │   ├── bollinger_bands.py
│   │   │   ├── high_low_channel.py
│   │   │   ├── roc.py
│   │   │   └── volume_ma.py
│   │   └── builtin/
│   │       ├── __init__.py
│   │       ├── ma_cross.py
│   │       ├── momentum.py
│   │       ├── bollinger_revert.py
│   │       ├── trend_breakout.py
│   │       ├── combined.py
│   │       ├── ml_scoring.py
│   │       └── ml_top_n.py
│   │
│   ├── portfolio/                     # 账户总账
│   │   ├── __init__.py
│   │   ├── position.py
│   │   ├── portfolio.py
│   │   ├── snapshot.py
│   │   ├── attribution.py
│   │   ├── correlation.py
│   │   └── sector_analysis.py
│   │
│   ├── broker/                        # 撮合器
│   │   ├── __init__.py
│   │   ├── order.py
│   │   ├── broker.py
│   │   ├── fees.py
│   │   ├── slippage.py
│   │   ├── paper_broker.py
│   │   └── live_broker.py
│   │
│   ├── risk/                          # 风控
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── basic.py
│   │   ├── live_risk.py
│   │   └── portfolio_risk.py
│   │
│   ├── backtest/                      # 回测引擎
│   │   ├── __init__.py
│   │   ├── engine.py
│   │   ├── types.py
│   │   ├── cross_sectional_engine.py  # 截面轮动回测
│   │   └── validator.py              # 回测结果校验
│   │
│   ├── factor/                        # 因子系统
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── engine.py
│   │   ├── pipeline.py
│   │   ├── store.py
│   │   ├── builtin/                   # 14 个 A 股因子
│   │   │   ├── __init__.py
│   │   │   ├── momentum.py
│   │   │   ├── reversal.py
│   │   │   ├── volatility.py
│   │   │   ├── volume_price.py
│   │   │   ├── technical.py
│   │   │   └── fundamental_proxy.py
│   │   └── analysis/                  # 因子分析
│   │       ├── __init__.py
│   │       ├── ic.py
│   │       ├── quantile.py
│   │       ├── correlation.py
│   │       ├── cross_sectional.py
│   │       └── report.py
│   │
│   ├── ml/                            # 机器学习
│   │   ├── __init__.py
│   │   ├── types.py
│   │   ├── dataset.py
│   │   ├── trainer.py
│   │   ├── predictor.py
│   │   ├── cross_sectional_trainer.py
│   │   ├── feature_importance.py
│   │   └── tracking.py               # MLflow 集成
│   │
│   ├── simulation/                    # 模拟盘
│   │   ├── __init__.py
│   │   └── paper_engine.py
│   │
│   ├── reporting/                     # 绩效报告
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── quantstats_reporter.py
│   │   └── formatters.py
│   │
│   ├── web/                           # FastAPI Web 界面
│   │   ├── __init__.py
│   │   ├── app.py                     # 应用工厂 + 路由注册
│   │   ├── nav.py                     # 统一导航 + 共享样式
│   │   ├── data_pages.py             # 数据管理页面
│   │   ├── factor_pages.py           # 因子分析页面
│   │   ├── ml_pages.py              # ML 选股页面
│   │   ├── rotation_pages.py         # 轮动回测页面
│   │   └── dashboard.py             # 仪表盘
│   │
│   └── execution/                     # 应用层 / 用户入口
│       ├── __init__.py
│       ├── runner.py
│       ├── batch_runner.py
│       ├── optimizer.py
│       ├── param_scanner.py
│       ├── portfolio_runner.py
│       ├── portfolio_evaluator.py
│       ├── walk_forward.py
│       ├── evaluator.py
│       ├── trading_engine.py
│       ├── environment.py
│       └── cli/
│           ├── __init__.py
│           ├── main.py
│           ├── factor_cmd.py
│           └── ml_cmd.py
│
├── tests/                             # 测试（镜像 qs/ 结构）
│   ├── conftest.py
│   ├── unit/                          # 906 个单元测试
│   │   ├── market/
│   │   ├── storage/
│   │   ├── strategy/
│   │   ├── portfolio/
│   │   ├── broker/
│   │   ├── risk/
│   │   ├── backtest/
│   │   ├── factor/
│   │   ├── ml/
│   │   ├── web/
│   │   └── ...
│   ├── integration/
│   └── e2e/
│
└── scripts/                           # 杂项脚本
```

## 5. 模块依赖矩阵

> 读法：行表示"调用方"，列表示"被调用方"。✅ = 可以依赖；❌ = 禁止依赖；🔴 = 自身。
> Phase 1 的 10 模块矩阵已扩展为 15 模块（加入 factor/ml/web/simulation/market.universe）。

| 调用方 ↓ \ 被调用方 → | commons | market | storage | strategy | portfolio | broker | risk | backtest | reporting | execution | factor | ml | web | simulation | market.u |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **commons**    | 🔴 | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **market**     | ✅ | 🔴 | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |
| **storage**    | ✅ | ❌ | 🔴 | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **strategy**   | ✅ | ✅ | ❌ | 🔴 | ✅(只读) | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | ✅ | ❌ | ❌ | ❌ |
| **portfolio**  | ✅ | ✅ | ❌ | ❌ | 🔴 | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **broker**     | ✅ | ✅ | ❌ | ❌ | ✅ | 🔴 | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **risk**       | ✅ | ✅ | ❌ | ❌ | ✅ | ✅ | 🔴 | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **backtest**   | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ | ✅ | 🔴 | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **reporting**  | ✅ | ❌ | ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | 🔴 | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **execution**  | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 🔴 | ✅ | ✅ | ❌ | ✅ | ✅ |
| **factor**     | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | 🔴 | ❌ | ❌ | ❌ | ❌ |
| **ml**         | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | 🔴 | ❌ | ❌ | ❌ |
| **web**        | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ | ✅ | ✅ | ✅ | 🔴 | ✅ | ✅ |
| **simulation** | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | 🔴 | ❌ |
| **market.u**   | ✅ | 🔴 | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | 🔴 |

**注：** market.universe 是 market 的子模块，标记为 market.u 以节省列宽。web 是顶层 UI，可依赖大多数模块。

---

## 6. 架构图（端到端视图）

```
┌────────────────────────────────────────────────────────────────────────┐
│                         用户触达层                                      │
│                                                                        │
│    $ python -m qs run-backtest ...        Jupyter Notebook             │
│                  │                                  │                   │
│                  ▼                                  ▼                   │
│              ┌────────────────────────────────────────────┐            │
│              │   qs.execution.runner.run_backtest()       │            │
│              │   qs.execution.cli.*                       │            │
│              └────────────────────┬───────────────────────┘            │
└───────────────────────────────────┼────────────────────────────────────┘
                                    │ 装配组件
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                         应用编排层（backtest）                          │
│                                                                        │
│              ┌────────────────────────────────────────────┐            │
│              │         BacktestEngine.run()               │            │
│              │   ┌─────────────────────────────────┐      │            │
│              │   │ for bar in data_feed:           │      │            │
│              │   │   clock.advance(bar)            │      │            │
│              │   │   strategy.on_bar(bar)          │      │            │
│              │   │   risk.check(signal)            │      │            │
│              │   │   broker.submit(order)          │      │            │
│              │   │   portfolio.apply_trade(trade)  │      │            │
│              │   └─────────────────────────────────┘      │            │
│              └────────────────────┬───────────────────────┘            │
└───────────────────────────────────┼────────────────────────────────────┘
                                    │ 协调
              ┌─────────────────────┼─────────────────────┐
              ▼                     ▼                     ▼
┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│   strategy       │    │     risk         │    │     broker       │
│  ┌────────────┐  │    │  ┌────────────┐  │    │  ┌────────────┐  │
│  │ MACross... │  │    │  │ BasicRisk  │  │    │  │ Simulated  │  │
│  └────────────┘  │    │  └────────────┘  │    │  └────────────┘  │
└──────────────────┘    └──────────────────┘    └──────────────────┘
              │                     │                     │
              ▼                     ▼                     ▼
        ┌──────────────────────────────────────────────────────┐
        │              portfolio (聚合根)                       │
        │   ┌────────────┐  ┌─────────────┐  ┌────────────┐   │
        │   │ Position   │  │ EquityCurve │  │ TradeLog   │   │
        │   └────────────┘  └─────────────┘  └────────────┘   │
        └──────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                         基础设施层（适配器）                            │
│                                                                        │
│   ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────┐ │
│   │ AkshareData  │  │ ParquetStore │  │ QuantStats   │  │ Loguru   │ │
│   │ Loader       │  │              │  │ Reporter     │  │ Logger   │ │
│   │ (akshare)    │  │ (pyarrow)    │  │ (quantstats) │  │          │ │
│   └──────────────┘  └──────────────┘  └──────────────┘  └──────────┘ │
└────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                         外部世界                                       │
│                                                                        │
│        akshare API          Parquet 文件          HTML 报告            │
│        (网络)               (本地磁盘)            (本地磁盘)           │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 7. 数据流（端到端）

> 与 domain_model.md §3 的动态流程图互补：那张图讲"一次 Bar 推进"，这张图讲"一次完整回测从命令到报告"。

```
[1] 用户执行命令
    $ python -m qs run-backtest --symbol 510300 --strategy ma_cross ...

[2] CLI 解析参数（qs.execution.cli.backtest_cmd）
    │
    ▼
[3] 调用 run_backtest()（qs.execution.runner）
    │
    ├─ 装配组件：
    │   ├─ AkshareDataLoader（如需下载）
    │   ├─ ParquetStore（写盘）
    │   ├─ ParquetDataFeed（读盘）
    │   ├─ MACrossStrategy(fast=5, slow=20)
    │   ├─ BasicRiskManager(RiskRules(...))
    │   ├─ SimulatedBroker(SlippageModel, FeeModel)
    │   ├─ Portfolio(cash=1_000_000)
    │   ├─ SimulatedClock()
    │   └─ BacktestEngine(data_feed, strategy, risk, broker, portfolio, clock)
    │
    ▼
[4] BacktestEngine.run()  ← 详见 domain_model.md §3
    │
    ▼
[5] 产出 BacktestResult
    ├─ portfolio（含完整 EquityCurve 和 TradeLog）
    └─ 元数据（symbol、参数、数据 SHA256、起止时间）
    │
    ▼
[6] QuantStatsReporter.generate(result, output_path)
    ├─ 转 pandas DataFrame 喂给 QuantStats
    ├─ QuantStats 出 HTML
    └─ CSV 输出：trades.csv, equity.csv
    │
    ▼
[7] 返回报告路径给用户
    data/reports/510300_ma_cross_20260602_153022.html
```

---

## 8. 关键设计决策

### 8.1 为什么 Strategy 不直接调 Broker？

**问题：** 让 Strategy 调 `broker.buy()` 不是更直接吗？

**答案：** 不行。两个理由：
1. **回测/实盘一致性**：Strategy 一旦直接依赖 Broker，调试时就得接 Broker；用 Signal 隔离，Strategy 就只关心"我看到了什么、想做什么"，不关心谁去执行。
2. **可测试性**：Strategy 单测时不需要造 Broker mock，只要给它 MarketData 看它产出什么 Signal。

### 8.2 为什么 Portfolio 不在 Strategy 里？

**问题：** Strategy 持有 Portfolio 不是更方便访问吗？

**答案：** 不行。会让 Strategy 直接改 Portfolio，绕过风控。正确做法是 Portfolio 由 Engine 持有，Strategy 通过 `PortfolioView`（只读快照）访问当前状态。

### 8.3 为什么不用 dataclass 而是 pydantic？

**决策：** Domain Core 用 **dataclasses**（标准库），基础设施层（如 Settings、CLI 参数）可用 pydantic v2。

**理由：**
- Domain Core 追求"零外部依赖"（除 pandas/numpy），便于未来剥离复用
- pydantic v2 校验开销虽小但存在；Domain Core 里值对象频繁创建，dataclasses 更轻
- 基础设施层用 pydantic 是因为它对配置/校验场景更友好

### 8.4 为什么不用 SQLAlchemy / ORM？

**决策：** Phase 1 不用任何 ORM。

**理由：**
- Parquet 文件本质是"按列存储的表格"，pandas 直接 to_parquet/read_parquet 即可
- 行情数据没有"关系"，没有 join 需求
- ORM 会把简单的事情复杂化，违反大道至简

### 8.5 为什么不用 Celery / 异步任务？

**决策：** Phase 1 全程**同步**，不引入 asyncio / Celery。

**理由：**
- 回测是 CPU 密集型，不是 IO 密集型
- 单品种数据量小，下载可同步完成（< 30 秒）
- 异步会让调试复杂度指数上升
- ⏳ Phase 3 实盘可能需要异步（订单状态推送），到时再说

### 8.6 为什么不用消息队列（Kafka / Redis Stream）？

**决策：** Phase 1 用**进程内事件循环**（简单的 for + 函数调用）。

**理由：**
- 单进程内的事件传递 = 函数调用，最简单
- 消息队列是分布式场景才需要的
- vn.py 的 EventEngine 看似高大上，但其本质也就是个发布订阅，Phase 1 不需要

---

## 9. 技术选型最终确认

> 在 market_research.md §5 候选技术栈的基础上，结合 prd.md 决策做最终锁定。

### 9.1 核心依赖（运行时）

| 库 | 版本约束 | 用途 |
|---|---|---|
| **python** | `>=3.11,<3.15` | 类型系统、match-case、性能 |
| **pandas** | `>=2.0,<3.0` | DataFrame 操作 |
| **numpy** | `>=1.24` | 数值计算 |
| **pyarrow** | `>=14.0` | Parquet 读写 |
| **akshare** | `>=1.12` | A 股数据源（主） |
| **baostock** | — | A 股数据源（备用，实时行情） |
| **quantstats** | `>=0.0.62` | 绩效报告 |
| **loguru** | `>=0.7` | 日志 |
| **pydantic** | `>=2.5,<3.0` | 配置校验（仅基础设施层） |
| **pydantic-settings** | `>=2.1` | Settings 加载 |
| **click** | `>=8.1` | CLI 框架 |
| **matplotlib** | `>=3.7` | 图表绘制 |
| **fastapi** | `>=0.136.3` | Web 界面框架 |
| **uvicorn** | `>=0.48.0` | ASGI 服务器 |
| **scipy** | `>=1.17.1` | 科学计算（优化器） |
| **lightgbm** | `>=4.0` | ML 模型（梯度提升） |
| **xgboost** | `>=2.0` | ML 模型（梯度提升） |
| **scikit-learn** | `>=1.3` | ML 工具（数据集划分等） |
| **joblib** | `>=1.3` | 模型序列化 |
| **mlflow** | `>=2.8` | ML 实验追踪 |
| **python-multipart** | `>=0.0.32` | FastAPI 表单处理 |
| **python-docx** | `>=1.2.0` | Word 文档生成 |

### 9.2 开发依赖

| 库 | 用途 |
|---|---|
| **pytest** | 测试框架 |
| **pytest-cov** | 覆盖率 |
| **pytest-mock** | mock |
| **ruff** | lint + format（替代 black + flake8 + isort） |
| **mypy** | 类型检查（核心域 strict） |
| **pre-commit** | git hooks |
| **import-linter** | 依赖规则校验 |
| **radon** | 圈复杂度 / 行数检查 |
| **httpx** | Web 测试 HTTP 客户端 |

### 9.3 明确不引入

❌ 任何 ORM（SQLAlchemy 等）
❌ 任何数据库（SQLite / Redis / ClickHouse 等）
❌ 消息队列（Kafka / Redis Stream）
❌ GUI 框架（PySide / Tkinter）
❌ Docker（实盘前再引入）
❌ Jupyter 仅作为研究工具，不进生产代码路径

---

## 10. 跨平台策略

| 平台 | Python | 关键依赖 | 风险 |
|---|---|---|---|
| macOS（开发主力） | 3.11+ | 全部兼容 | 无 |
| Linux（部署） | 3.11+ | 全部兼容 | 无 |
| Windows | 3.11+ | pyarrow 提供 wheel；akshare 纯 Python | 注意文件路径分隔符（用 `pathlib.Path`） |

**约定：**
- 所有路径用 `pathlib.Path`，禁止字符串拼接
- 日志路径用 `Path.home() / ".qs" / "logs"` 等跨平台写法
- 数据目录默认 `./data`，可由 `--data-dir` 覆盖
- CI：macOS + Linux 必跑；Windows 至少本地手动验证

---

## 11. 可观测性策略

| 关注点 | 实现 |
|---|---|
| 日志分级 | DEBUG / INFO / WARNING / ERROR |
| 日志格式 | `"<green>{time}</green> <level>{message}</level>"`（loguru 默认） |
| 进度反馈 | 数据下载、回测主循环用 tqdm 进度条 |
| 错误信息 | 必须告诉用户"怎么修"，不能只说"出错了" |
| 调试模式 | `--verbose` 开 DEBUG 日志；`--debug` 单步可调 |
| 可复现性 | 回测报告元数据含：数据文件 SHA256、所有参数、Python 版本、依赖版本 |

---

## 12. 测试策略

### 12.1 测试金字塔

```
            ┌──────────┐
            │   E2E    │   少量：CLI 完整流程
            ├──────────┤
            │ Integr.  │   适量：跨模块（如 Engine + Strategy + Broker）
            ├──────────┤
            │  Unit    │   大量：每个类独立测试
            └──────────┘
```

### 12.2 覆盖率要求

| 模块 | 覆盖率要求 |
|---|---|
| commons / market / portfolio / broker / risk / strategy / backtest | **≥ 80%** |
| execution / reporting | ≥ 60% |
| 整体 | ≥ 75% |

### 12.3 关键测试场景

| # | 场景 | 类型 |
|---|---|---|
| T1 | 双均线策略 10 年回测，结果与基线一致（hash 比对） | E2E |
| T2 | 同一参数两次回测结果完全一致 | Unit |
| T3 | 卖出数量超过持仓时风控拒绝 | Unit |
| T4 | 买入数量不是 100 整数倍时风控自动调整 | Unit |
| T5 | 单日亏损 -5% 触发当日停止 | Unit |
| T6 | 最大回撤 -20% 触发整个回测停止 | Integration |
| T7 | 停牌日 Bar 被跳过 | Unit |
| T8 | 加载数据时若文件损坏必须报错 | Unit |
| T9 | macOS / Linux / Windows 三平台路径正确 | Unit |
| T10 | 同一份数据前复权 vs 后复权回测，权益曲线一致 | Integration |

---

## 13. 技术实现细节决策（已锁定，架构师直接定 ✅）

> 说明：以下 8 项均为**纯技术实现细节**，由架构师直接决策，无需用户确认。
> 用户若对任何一项有异议，可在任意阶段提出修订。

| # | 决策项 | 已锁定值 | 大白话解释 |
|---|---|---|---|
| **A1** | **依赖锁定文件** | `requirements.txt` + `requirements-dev.txt`，用 `pip freeze` 锁版本 | 把"项目用了哪些库、各是什么版本"记下来，别人或未来的自己装的时候版本不会乱 |
| **A2** | **import-linter 强制依赖规则** | 引入 | 一个工具，自动检查"代码有没有违反 §5 的依赖规则"，违反就报错 |
| **A3** | **mypy 严格度** | 核心域 strict；其他默认 | mypy 是类型检查器；"strict" 表示对核心业务代码要求最严格，类型错误必报 |
| **A4** | **包元信息文件** | `pyproject.toml`（PEP 621 标准） | Python 现代项目用来描述"这个包叫什么、版本、入口"的标准文件 |
| **A5** | **CLI 框架** | click | 写命令行工具的辅助库，让 `python -m qs download ...` 这种命令容易写 |
| **A6** | **配置文件格式** | toml + CLI 参数覆盖 | toml 是一种简洁的配置文件格式；命令行参数优先级更高，可覆盖配置 |
| **A7** | **日志输出** | 同时输出到控制台和文件 | 控制台看关键信息，文件留详细日志，便于事后排错 |
| **A8** | **测试覆盖率门槛** | 核心域 ≥80%、整体 ≥75%，未达 CI 失败 | 强制要求代码必须有足够测试，没达到就不能合并 |

---

## 14. Phase 2~6 架构演进

> Phase 1 架构设计（§1~§13）保持不变，以下记录 Phase 2~6 的增量变更。

### 14.1 新增模块

#### `factor` — 因子计算引擎（Phase 4）

**职责：** 因子 ABC 抽象 + 14 个 A 股因子 + 因子引擎 + 因子分析（IC/IR/分层/相关性）。

**对外 API：**
```python
from qs.factor import FactorABC, FactorEngine, FactorStore
from qs.factor.analysis import FactorAnalyzer
from qs.factor.factors import (SMAFactor, EMAFactor, RSIFactor, MACDFactor, ...)
```

**依赖规则：** 可依赖 `commons`、`market`、`storage`；不可依赖 `strategy`、`broker`、`execution`。

**目录结构：**
```
qs/factor/
├── __init__.py
├── base.py              # FactorABC
├── engine.py            # FactorEngine
├── store.py             # FactorStore (Parquet)
├── pipeline.py          # FactorPipeline (面板数据加载)
├── analysis/
│   ├── __init__.py
│   ├── ic.py            # IC/IR 分析
│   ├── layer.py         # 分层回测
│   ├── correlation.py   # 因子相关性
│   └── report.py        # 因子分析 HTML 报告
└── factors/
    ├── __init__.py
    └── *.py              # 14 个因子实现
```

---

#### `ml` — 机器学习选股（Phase 4）

**职责：** LightGBM/XGBoost 训练/预测 + 截面选股 + 时序防泄露 + 实验追踪。

**对外 API：**
```python
from qs.ml import CrossSectionalTrainer, MLConfig, MLScoringStrategy
from qs.ml.tracking import ExperimentTracker
```

**依赖规则：** 可依赖 `commons`、`factor`（读因子数据）；不可依赖 `broker`、`execution`、`web`。

**目录结构：**
```
qs/ml/
├── __init__.py
├── types.py             # MLConfig, StockScore
├── cross_sectional_trainer.py  # LightGBM/XGBoost 截面训练
└── tracking.py          # ExperimentTracker (MLflow 封装)
```

---

#### `market.universe` — 股票池管理（Phase 5）

**职责：** HS300/ZZ500 成分股获取 + 面板数据构建。

**对外 API：**
```python
from qs.market.universe import UniverseManager
```

**依赖规则：** 可依赖 `commons`、`market`（数据加载）、`storage`；不可依赖 `strategy`、`backtest`。

---

#### `web` — 极简 Web 界面（Phase 6）

**职责：** FastAPI 提供 HTML 页面，展示回测/因子/ML/数据管理。

**对外 API：**
```
python -m qs.web.app     # 启动 Web 服务
路由：/ /backtest /compare /factor /ml /live /data
```

**依赖规则：** 可依赖所有模块（Web 是最上层展示层）。

**目录结构：**
```
qs/web/
├── __init__.py
├── app.py               # FastAPI 应用 + 首页/回测/对比/行情路由
├── nav.py               # 统一导航栏 + 共享 CSS
├── factor_pages.py      # 因子分析页面
├── ml_pages.py          # ML 选股页面
└── data_pages.py        # 数据管理页面
```

---

### 14.2 回测引擎扩展（Phase 5）

`backtest` 模块新增 `CrossSectionalEngine`，用于多股截面轮动回测：

- **模式 1：预训练** — 用一次性训练好的模型对全区间打分
- **模式 2：Walk-forward** — 每个再平衡日用窗口内数据重新训练，消除前视偏差
- 支持等权持仓、Top-N 选股、可配置再平衡间隔

### 14.3 技术栈变更

| 变更项 | Phase 1 设计 | Phase 6 实际 |
|---|---|---|
| 包管理 | pip + requirements.txt | **uv + pyproject.toml** |
| Web 框架 | ❌ 不引入 | **FastAPI**（Phase 6 引入） |
| ML 库 | 无 | lightgbm, xgboost, scikit-learn, scipy |
| 实验追踪 | 无 | mlflow（本地 SQLite） |
| 数据源 | akshare | akshare（主）+ BaoStock（备用） |

### 14.4 扩展后的依赖矩阵

在原有 10×10 矩阵基础上，新增模块的依赖关系：

| 模块 | 可依赖 | 不可依赖 |
|---|---|---|
| **factor** | commons, market, storage | strategy, broker, execution |
| **ml** | commons, factor, market, storage | broker, execution, web |
| **market.universe** | commons, market, storage | strategy, backtest |
| **web** | 所有模块 | 无（最上层） |

### 14.5 项目规模（Phase 6 终态）

| 指标 | Phase 1 设计 | Phase 6 实际 |
|---|---|---|
| 生产代码 | ~3000~5000 行 | **15,684 行** |
| 测试代码 | 1:1~1.5:1 | **14,321 行**（比例 0.91:1） |
| 测试数 | — | **906 个** |
| Sprint 数 | — | **29 个** |
| 一级模块 | 10 | **14** |

---

## 15. 产出总结

✅ 已完成：
1. 设计原则（7 条，按优先级）
2. 三层架构（应用 / 领域 / 基础设施）
3. 10 + 4 个一级模块详细定义（含职责、API、依赖、目录）
4. 完整目录结构（具体到文件级）
5. 模块依赖矩阵（10×10 + 扩展 4 模块）
6. 端到端架构图
7. 端到端数据流（从命令到报告）
8. 6 项关键设计决策的理由
9. 技术选型最终锁定（运行时 + 开发依赖 + 排除清单）
10. 跨平台策略、可观测性策略、测试策略
11. **Phase 2~6 架构演进记录（§14）**

---

**文档版本：** v2.0
**最后更新：** 2026-06-04
**当前状态：** Phase 1~6 全部完成，906 测试全绿
