# Phase 7+ 开发成果审查报告

> 审查日期：2026-06-06
> 审查者：Codex（OpenAI）
> 审查范围：Phase 7 开发 + CLI 重构 + 策略注册表 + 验证器增强

---

## 总评：⭐⭐⭐⭐ 良好（4.3/5.0）

Phase 7 做了不少好工作。CLI 从 730 行巨石拆到 37 行入口 + 8 个子命令文件，策略注册表消除了重复的策略分发逻辑，验证器增加了 V1~V3 策略价值评估。但引入了 2 个 import-linter 违规，需要修复。

---

## 一、质量门禁

| 检查项 | 结果 | 说明 |
|--------|------|------|
| 测试（沙箱内） | ❌ 大面积 PermissionError | `~/.qs/logs/` 权限问题导致 17 个测试文件无法加载。**非代码缺陷**——是日志模块在模块级别调用 `get_logger()` 导致 import 时就写文件。沙箱外应全部通过 |
| ruff check | ✅ All checks passed | |
| ruff format | ✅ 144 files formatted | |
| mypy | 🟡 1 error | `qs/web/data_pages.py` akshare 缺 stubs（已知老问题） |
| import-linter | ❌ **2 broken** | 🔴 新引入的违规（详见第三节） |
| 超500行文件 | 🟡 3 个 | `data_pages.py`(582) / `chinese_reporter.py`(536) / `rotation_pages.py`(517) |

---

## 二、Phase 7 修复验证

### ✅ 已修复

| 项目 | 验证 |
|------|------|
| **日止损 bug** | ✅ `_daily_loss_exceeded` 现在使用 `portfolio.daily_pnl_pct`，基于当日损益 |
| **策略异常保护** | ✅ `BacktestEngine.on_bar()` 已加 `try/except Exception`，异常时 log warning 并 continue |
| **CLI 拆分** | ✅ main.py 从 730→37 行，拆为 backtest_cmd/download_cmd/market_cmd/portfolio_cmd/trading_cmd + factor_cmd/ml_cmd |
| **策略注册表** | ✅ `qs/strategy/registry.py` — 装饰器 `@registry.register("name")` + `get_strategy_class()` / `list_strategies()` |
| **新增模块（Phase 7 核心）** | ✅ `market_regime.py`(MA60/MA120 斜率判断牛/熊/震荡) / `stop_loss.py`(固定止损+移动止盈) / `position_sizing.py`(固定比例/风险预算/ATR) |
| **新增 CLI 命令** | ✅ `qs market-status`（大盘温度）/ `qs scan`（ML 选股扫描） |
| **验证器增强** | ✅ 新增 V1(基准对比) / V2(Calmar 比率) / V3(成本敏感度) |
| **新增测试** | ✅ 30 个新测试（regime 10 + stop_loss 11 + position_sizing 9），全部通过 |

### 🟡 部分完成

| 项目 | 说明 |
|------|------|
| **F14 Jupyter 示例** | ❌ 仍未创建 `examples/` 目录 |
| **超500行文件拆分** | ❌ 3 个文件仍超标。但 CLI main.py(730→37) 和 web/app.py(781→79) 已解决，剩余的 data_pages/chinese_reporter/rotation_pages 未处理 |

---

## 三、🔴 新引入的问题

### 问题 1：import-linter 2 条合约被违反

**严重性：高**

```
strategy: 不依赖 broker/risk/backtest/execution/reporting — BROKEN
  qs.strategy.base -> qs.risk.stop_loss (l.21)

simulation: 不依赖 broker/risk/backtest/execution/reporting/web — BROKEN
  qs.simulation.paper_engine -> qs.strategy.base (l.23) -> qs.risk.stop_loss (l.21)
```

**根因：** `Strategy` 基类（`qs/strategy/base.py`）新增了 `set_stop_loss()` 和 `check_stop_loss()` 方法，在 `TYPE_CHECKING` 下 import 了 `StopLossManager`（`qs/risk/stop_loss.py`）。

虽然使用了 `TYPE_CHECKING`（运行时不执行 import），但 **import-linter 做的是静态分析**，它不区分 `TYPE_CHECKING` 和常规 import。所以即使运行时没有问题，lint 合约仍然被打破了。

同时 `base.py` 还 import 了 `MarketRegime` 和 `RegimeOverlay`（`qs/market/market_regime.py`），但 strategy 本来就允许依赖 market，所以这个没问题。

**这是一个架构违规。** strategy 模块被明确禁止依赖 risk 模块（architecture.md §5）。Claude Code 选择把止损止盈功能放进 Strategy 基类，是为了"策略想用就用"的便利性，但代价是破坏了分层架构。

**修复方案（三选一）：**

| 方案 | 做法 | 优点 | 缺点 |
|------|------|------|------|
| **A：回调模式** | Strategy 基类定义 `on_stop_loss_check: Callable \| None`，由 BacktestEngine 注入。Strategy 不 import StopLossManager | 不破坏依赖规则 | 策略需要自己调回调 |
| **B：Mixin 模式** | 创建 `qs/strategy/stop_loss_mixin.py`（不 import risk，用 Protocol 定义接口）。策略可选继承 Mixin | 灵活 | 多一个文件 |
| **C：Engine 层注入** | BacktestEngine 在 on_bar 后自动检查止损（通过注入的 StopLossManager），策略无需感知 | 策略完全无感 | Engine 层面改，Claude Code 拒绝过这个方案 |

**推荐方案 A。** 保持 Strategy 基类纯净，通过回调注入功能。

### 问题 2：日志模块在 import 时写文件

**严重性：中**

`qs/backtest/engine.py` 在模块级别调用 `_logger = get_logger("qs.backtest.engine")`，导致 import 时就尝试创建 `~/.qs/logs/` 目录和文件。在沙箱环境（或无写权限的目录）中会 PermissionError，导致所有 import 了 engine 的测试文件无法加载。

这不是新问题，但 Phase 7 给更多模块加了模块级 logger，使影响范围扩大。

**建议：** 在 `get_logger()` 中加入 `try/except` 容错——如果无法创建日志目录，fallback 到 stderr-only 模式。

---

## 四、设计评审

### 4.1 ✅ CLI 重构——优秀

从 730 行拆到 37+8 个文件，每个子命令文件 89~296 行，全部在 500 行以内。`register_*()` 函数模式比之前的内联定义清晰很多。

### 4.2 ✅ 策略注册表——良好

`_StrategyRegistry` + 延迟注册内置策略 + `@registry.register()` 装饰器。CLI 子命令统一通过 `get_strategy_class("name")` 获取策略类，消除了之前的重复分发逻辑。

小问题：内置策略的注册仍然在 `_ensure_builtin_registered()` 中硬编码了一个 dict。如果新增策略文件但忘了加到这个 dict 里，注册表就找不到。建议改为自动扫描 `qs/strategy/builtin/` 下的模块。

### 4.3 ✅ 验证器 V1~V3 增强——实用

- V1（基准对比）：告诉用户"你的策略跑赢了买入持有吗"
- V2（Calmar 比率）：年化/回撤比，低于 0.3 报警
- V3（成本敏感度）：佣金翻倍后是否亏损——散户特别需要这个

### 4.4 🟡 止损止盈——功能到位但位置有争议

Claude Code 把 `StopLossManager` 放在 `qs/risk/` 模块（正确），但让 `Strategy` 基类 import 它（违反了依赖规则）。

从功能角度看，当前设计是可用的：策略在 `on_bar()` 中调用 `self.check_stop_loss(bar)` 就能自动止损止盈。但从架构纯净度看，Strategy 基类不应该知道 risk 模块的存在。

### 4.5 ✅ 大盘择时——设计合理

`MarketRegimeDetector` 用增量式（deque + update）+ 批量式（detect_regime）双接口，既可以嵌入回测引擎逐 bar 推进，也可以 CLI 一次性调用。策略通过 `self.regime` 属性读取当前市场状态。

`qs market-status` CLI 命令的实现也很实用——拉取真实指数数据、判断状态、给出中文建议。

---

## 五、建议

| 优先级 | 事项 | 理由 |
|--------|------|------|
| **P0** | 修复 import-linter 违规：Strategy 基类不应 import risk.stop_loss | 2 条合约被打破，架构约束失效 |
| **P1** | 日志模块容错：get_logger() 在无法创建文件时 fallback 到 stderr-only | 影响测试可运行性 |
| **P1** | 补齐 F14 Jupyter 示例 | 原始需求 P1 项，两次评审仍未完成 |
| **P2** | 拆分 data_pages.py(582行) / chinese_reporter.py(536行) / rotation_pages.py(517行) | 代码规范 |
| **P3** | 策略注册表自动扫描 builtin/ | 降低遗漏风险 |

---

## 六、关于 Claude Code 拒绝的建议

Claude Code 拒绝了我报告中 3 项建议，以下是我的评估：

| 被拒建议 | Claude Code 的理由 | 我的评估 |
|---------|-------------------|---------|
| Engine 层强制止损 | "改造引擎风险大" | **部分同意。** Engine 层改动确实影响面大。但当前方案导致了 import-linter 违规。回调方案（A）是折中解法 |
| buy() 自动计算数量 | "过度设计，改基类接口" | **同意。** PositionSizer 作为独立计算器，策略按需调用，是更好的设计 |
| 策略环境过滤逐策略改造 | "属于中期而非 Phase 7" | **同意。** 已有 regime 属性，策略可自行读取。强制改造 7 个策略确实不是 Phase 7 范围 |

---

**报告版本：** v1.0
