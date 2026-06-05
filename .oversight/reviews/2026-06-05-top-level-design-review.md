# 顶层功能设计评审报告

> 评审日期：2026-06-05
> 评审者：Codex（OpenAI）
> 评审视角：以 `你是项目总指挥.md` 和 `docs/vision.md` 为最高准则，从**科学性、合理性、实用性、易用性、完整性**五个维度评估当前功能设计。

---

## 总评：⭐⭐⭐⭐ 良好（4.0/5.0）

系统在架构分层、模块解耦、可测试性方面表现出色。核心域（回测引擎 + 策略框架 + 风控）设计扎实，与 vision.md 的"大道至简"理念高度一致。主要不足集中在几个具体的设计决策和易用性细节上。

---

## 一、科学性（4.5/5）

### ✅ 做得好的

**1. 事件驱动回测引擎（科学）**

`BacktestEngine` 采用经典的事件循环：`DataFeed → Strategy → RiskManager → Broker → Portfolio`，逐 bar 推进。这是业界验证过的架构（Backtrader/Zipline 同款），不存在前视偏差风险——策略只能看到当前及之前的 bar。

**2. Walk-forward 验证（科学）**

`WalkForwardValidator` + `CrossSectionalEngine(walk_forward=True)` 滚动训练，严格防止了 ML 策略的前视偏差。这是量化研究中最重要的方法论之一，系统在 Phase 5 就实现了，比很多成熟项目做得更早。

**3. 回测结果验证器（科学）**

`backtest/validator.py` 的 H1~H5 硬约束检查（现金非负、权益非负、回撤≤100%、成交价非负、持仓非负）+ S1~S7 策略健康诊断，是一个经常被忽视但极其重要的组件。它从数学不变量角度验证回测结果的正确性，而非仅看指标好看。

**4. 因子-策略分离（科学）**

`Factor`（批量式、无状态、纯计算）与 `Strategy`（增量式、有状态、on_bar 驱动）是两种不同的计算范式，系统把它们放在不同模块且各自独立。因子引擎专注截面研究，策略引擎专注信号生成，互不干扰。

### 🟡 需要关注的

**1. 日止损检查的"累积性"问题**

`BasicRiskManager._daily_loss_exceeded()` 使用的是 `portfolio.total_pnl / portfolio.initial_cash`，这是**累积总盈亏**，不是"当日"盈亏。按设计意图"单日最大亏损止损（默认 -5%）"，应该比较的是当日权益变化，而非从回测开始到现在的总损益。如果前期盈利 20%，后续单日回撤 10% 也不会触发止损——这与风控意图不符。

**严重性：中。** 建议在 Phase 7 修复。

**2. 策略信号复用的"方向"语义**

`Signal` 的 `direction` 字段在 `buy()` 时设为 `"long"`，在 `sell()` 时也设为 `"long"`，用 `quantity` 的正负来区分买卖。这意味着 direction 字段实际上是"持仓方向"而非"交易方向"。对于当前仅做多的系统没问题，但如果未来要扩展做空，这个设计会产生歧义。

**严重性：低。** Phase 1~3 硬约束不做空，不影响当前使用。

**3. 缺少分红除权处理**

数据层有前复权（DEC-020），但没有专门处理分红除权的逻辑。依赖数据源（akshare/BaoStock）提供的前复权数据是合理的，但应在文档中明确说明"复权依赖数据源，系统自身不做复权计算"。

**严重性：低。** 对于日线级别策略研究，使用数据源提供的前复权数据是行业惯例。

---

## 二、合理性（4.0/5）

### ✅ 做得好的

**1. 分层架构执行到位**

三层架构（应用层 → 领域层 → 基础设施层）在实际代码中严格执行：
- 领域核心（strategy/portfolio/broker/risk）不依赖基础设施
- import-linter 11 条合约全部通过，证明架构约束被强制执行
- 这是整个项目最值得骄傲的设计特质

**2. 策略可插拔设计合理**

`Strategy` ABC 只要求实现 `on_bar()`，通过 `buy()/sell()` 产生信号。7 个内置策略（ma_cross/momentum/bollinger_revert/trend_breakout/combined/ml_scoring/ml_top_n）覆盖了从简单到复杂的典型策略类型，每个策略都控制在 300 行以内。

**3. 评估体系设计合理**

`BacktestEvaluator` 的三级评估（准确性 → 合理性 → 策略价值）+ ABCD 四级评级 + `validator.py` 的诊断，形成了完整的"回测结果能不能信"评估闭环。这是 architecture.md §1.1 P1 "结果可评估"原则的具体落地。

**4. CLI 命令体系覆盖完整**

17 个 CLI 命令（download/download-batch/run-backtest/batch-backtest/walk-forward/portfolio-backtest/run-rotation/paper-trade/live-trade + factor compute/analyze/analyze-cross + ml train/predict/backtest/train-cross）覆盖了从数据下载到研究分析到回测验证的完整流程。

### 🟡 需要关注的

**1. CLI main.py 中的策略分发逻辑重复**

`_get_strategy_factory()`、`_get_strategy_instance()`、`_import_*()` 等辅助函数在 main.py 中出现多次，且 `run_backtest`、`batch_backtest`、`portfolio_backtest` 等命令各自内联了策略选择逻辑。如果有新策略，需要在多个地方同时修改。

**建议：** 建立一个策略注册表（dict 或 dataclass），CLI 命令统一查询注册表。

**2. CrossSectionalEngine 没有复用 BacktestEngine**

`CrossSectionalEngine` 完全独立实现了回测循环（日期遍历 → 再平衡 → 买卖 → 权益快照），没有继承或复用 `BacktestEngine`。这意味着两个引擎在撮合、手续费、快照逻辑上可能存在微妙的差异。

**影响：** 当前的 `CrossSectionalEngine` 简化了单股撮合（直接按收盘价成交），对于 Top-N 轮动场景是合理的。但如果两个引擎的计算结果不一致（比如手续费处理），可能造成困惑。

**3. 报告生成存在三个并行体系**

- `reporter.py`（CsvReporter + Reporter ABC）
- `chinese_reporter.py`（ChineseReporter — 自研中文 HTML 报告）
- `quantstats_reporter.py`（QuantStats 封装）
- `portfolio_reporter.py`（组合报告）

四套报告系统并存。ChineseReporter 自研是因为 QuantStats 输出全英文不易懂，这很合理。但 Reporter ABC 基类与 ChineseReporter 的继承关系需要梳理清楚——目前 ChineseReporter 同时继承了 CsvReporter 的功能。

---

## 三、实用性（4.5/5）

### ✅ 做得好的

**1. 真实数据验证已跑通**

根据 roadmap.md §19.2 记录，系统已用 HS300 的 327 只真实股票跑通了完整流程：
- 数据下载（BaoStock）
- 因子计算 + IC 分析
- ML 训练（R²=0.0318，多股从 -1.85 提升到正值）
- Walk-forward 回测（+535.07%，夏普 3.09）

这些不是 toy example，而是真实市场数据，说明系统在真实场景下能跑通。

**2. 中文报告 + 大白话解释**

`ChineseReporter` 的设计非常贴合用户画像——"量化基础知识相对较少"。每个指标都有中文说明（如"总收益率：赚了多少钱"、"夏普比率：承担一份风险换多少份收益"），比 QuantStats 的英文报告实用得多。

**3. 14 个 A 股因子**

因子引擎实现了 14 个因子（动量/反转/波动率/成交量/技术形态/流动性/价格水平），覆盖了 A 股多因子选股的常用维度。批量计算 → 存储 → IC/IR 分析 → 分层回测的完整流水线已经可用。

**4. Web 界面补足了 CLI 的不足**

FastAPI Web 界面（7 个页面）让用户可以通过浏览器查看回测结果、因子分析、ML 训练效果，比纯 CLI 输出直观很多。导航栏 + 搜索选择组件提升了操作体验。

### 🟡 需要关注的

**1. 缺少端到端的"一键研究"流程**

当前工具链是碎片化的：download → factor compute → factor analyze → ml train → ml predict → run-rotation，每步都需要手动执行。对于一个想快速验证想法的用户，缺少一个"给定股票池 + 日期范围，自动完成全部流程并出报告"的快捷命令。

**建议：** 考虑增加 `qs research --universe hs300 --start 2020-01-01 --end 2025-12-31` 这样的端到端命令。

**2. 策略参数优化（Optimizer）与回测的衔接不够紧密**

`execution/optimizer.py` 实现了组合权重优化（等权/反波动率/风险平价），但 CLI 中没有暴露独立命令。Walk-forward 验证了策略参数是否过拟合，但没有自动寻优（grid search / Bayesian optimization）。

**3. 错误提示的友好性**

CLI 命令在数据不存在时报"错误：没有可用的数据，请先运行 qs download"，但没有告诉用户具体怎么下载（完整命令示例）。对于非技术用户，错误提示可以更引导性。

---

## 四、易用性（3.5/5）

### ✅ 做得好的

**1. CLI 命令命名清晰**

`qs download`、`qs run-backtest`、`qs run-rotation` 等命令名直观，`--help` 输出信息充分。

**2. 策略基类简洁**

继承 `Strategy` 只需实现 `on_bar()`，通过 `buy()/sell()` 产生信号，5 分钟就能写出一个新策略。

**3. Python API 可用**

`BacktestRunner` 提供了链式调用 API（`.strategy().cash().reporter().run()`），在 Jupyter 中使用方便。

### 🟡 需要关注的

**1. 缺少配置文件驱动的回测**

当前所有参数通过 CLI 选项传入。对于复杂的组合回测，命令行可能很长（如 `run-rotation` 有 10+ 个参数）。缺少"一个 YAML/TOML 文件描述回测配置，`qs run-backtest --config my_strategy.toml`"的工作流。

**2. 策略注册/发现机制缺失**

要使用自定义策略，用户需要修改 main.py 中的策略选择逻辑。缺少"把自己的策略文件放到某个目录，系统自动识别"的插件机制。

**建议：** 实现一个简单的策略注册表：
```python
# qs/strategy/registry.py
STRATEGIES = {}  # name → class 或 factory

def register(name: str):
    def decorator(cls):
        STRATEGIES[name] = cls
        return cls
    return decorator
```

**3. 内置策略的默认参数差异大**

各策略的默认参数不一致（ma_cross 用 fast/slow，trend_breakout 无参数，bollinger_revert 有自己的参数组），用户换策略时需要了解每个策略的参数含义。缺少一个 `qs run-backtest --strategy xxx --help` 的策略级参数说明。

---

## 五、完整性（4.0/5）

### ✅ 覆盖完整的功能

| 功能域 | 覆盖情况 | 评分 |
|--------|----------|------|
| 数据下载（单股/批量/多源） | ✅ akshare + BaoStock | 5/5 |
| 数据存储（Parquet） | ✅ raw + factors + models | 5/5 |
| 策略框架（ABC + 7个内置） | ✅ 从简单到复杂 | 5/5 |
| 回测引擎（单股/组合/截面轮动） | ✅ 三种引擎 | 5/5 |
| 风控规则（基础+组合+实盘） | ✅ 仓位/手数/止损/回撤/行业集中度 | 5/5 |
| 报告（CSV+中文HTML+QuantStats+组合） | ✅ 四套报告 | 4/5 |
| 因子系统（14个因子+IC/IR/分层/相关性） | ✅ | 5/5 |
| ML选股（LightGBM/XGBoost+截面训练） | ✅ | 5/5 |
| Walk-forward验证 | ✅ 单股+截面 | 5/5 |
| Web界面（7个页面） | ✅ | 4/5 |
| 模拟盘/实盘（Mock） | ✅ 接口设计到位 | 4/5 |
| 批量回测+筛选 | ✅ BatchRunner+Screener | 4/5 |
| 组合优化（等权/反波动率/风险平价） | ✅ | 4/5 |

### 🟡 缺失或不足的

**1. 没有数据更新/增量同步机制**

`qs download` 每次全量下载。如果用户已有 2020-2024 的数据，只想补 2025 年的，需要手动指定日期范围。缺少 `qs download --symbol 600519 --update`（自动检测最新数据日期并追加下载）。

**严重性：中。** 对日常使用影响较大。

**2. 缺少回测结果对比/历史管理**

虽然 Web 界面有策略对比页面，但 CLI 层面没有"列出历史回测结果"、"对比两次回测"的命令。回测报告存在 `data/reports/` 下但无结构化管理。

**严重性：低。** Web 界面部分覆盖。

**3. 缺少实时监控仪表盘**

模拟盘/实盘模式（paper-trade/live-trade）启动后，只有一个 WebSocket 推送信号的设计，但没有实时展示持仓、盈亏、风控状态的仪表盘。Web Dashboard 存在但与实时交易的连接不够紧密。

**严重性：低。** Phase 3 是 Mock 级别的实盘，暂不需要。

**4. 缺少策略对比的统计检验**

Walk-forward 验证了单策略是否过拟合，但缺少"策略 A vs 策略 B"的统计检验（如配对 t-test、bootstrap 检验）。对于严肃的量化研究，仅比较年化收益和夏普比率是不够的。

**严重性：低。** Phase 4+ 可考虑。

**5. 缺少仓位管理策略**

当前是"要么满仓买入要么清仓卖出"。缺少：
- 分批建仓（如 DCA 定投）
- 动态仓位调整（如 Kelly 公式、风险预算）
- 止盈/止损后的仓位恢复

`PortfolioOptimizer` 解决了多品种间的权重分配，但单品种内的仓位管理策略是缺失的。

**严重性：低。** 对 Phase 1 单品种场景，全进全出是合理的。

---

## 六、与最高准则的符合度

### `你是项目总指挥.md` 合规检查

| 准则 | 合规 | 说明 |
|------|------|------|
| 大道至简 | ✅ | 无数据库/消息队列/ORM，Parquet 文件存储，极简 FastAPI |
| 不基于开源项目二次开发 | ✅ | 全部自建，仅引入工具库 |
| DDD 领域核心纯净 | ✅ | import-linter 11/11 通过 |
| 单一职责 | ✅ | 15 个一级模块各司其职 |
| AI 友好（<500行/文件） | 🟡 | 4 个文件超标（data_pages.py 784, main.py 730, chinese_reporter.py 536, rotation_pages.py 517） |
| Spec + TDD + 自检流程 | ✅ | 906 测试，0.84:1 测试比 |
| 一次只做一个 Task | ✅ | 29 个 Sprint，顺序执行 |

### `vision.md` 五条不可妥协原则

| 原则 | 合规 | 说明 |
|------|------|------|
| 简单优先 | ✅ | |
| 回测与实盘统一 | ✅ | Strategy/RiskManager/Portfolio 完全无感，PaperEngine/LiveBroker 是不同的适配器 |
| 可复现性 | ✅ | 同一数据同一策略结果完全一致（无随机性来源） |
| AI 友好 | 🟡 | 文件行数存在超标 |
| 自建代码+工具库 | ✅ | |

---

## 七、综合建议（按优先级）

| 优先级 | 建议 | 依据 |
|--------|------|------|
| **P0** | 修复 `_daily_loss_exceeded` 的日止损逻辑（应用当日损益而非累积损益） | 科学性：风控意图与实现不一致 |
| **P1** | 建立策略注册表，消除 CLI 中的策略分发重复代码 | 合理性 + 易用性 |
| **P1** | 增加 `qs download --update` 增量更新 | 实用性：日常使用频率高 |
| **P1** | 增加 YAML/TOML 配置文件驱动的回测 | 易用性：复杂参数管理 |
| **P2** | 拆分超 500 行文件（main.py、data_pages.py） | 符合 PRIN-007 |
| **P2** | 增加"一键研究"端到端命令 | 实用性：降低使用门槛 |
| **P2** | 统一报告体系（明确 Reporter ABC 与 ChineseReporter 的关系） | 合理性：减少维护成本 |
| **P3** | 增加数据版本管理或更新时间记录 | 完整性 |
| **P3** | 增加策略统计检验（A vs B） | 完整性：严肃研究需要 |

---

## 八、结论

系统的核心设计是**科学、合理、实用**的。架构分层是项目最大的亮点——11 条 import-linter 合约全部通过在同类项目中极为罕见。回测引擎、因子系统、ML 管道三者的分离设计使得"研究型工作"（因子探索、模型训练）和"工程型工作"（回测执行、风控管理）互不干扰。

主要提升空间在于**易用性**：CLI 参数管理、策略注册/发现、增量数据更新等"日常使用体验"方面的改进，能让系统从"一个好用的回测框架"升级为"一个离不开的研究工具"。

最需优先修复的是日止损逻辑的科学性问题——风控是系统的安全底线，逻辑与意图必须严格一致。

---

**报告版本：** v1.0
**下次评审：** Phase 7 启动前或日止损修复后
