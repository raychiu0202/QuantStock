# 项目健康检查报告

> 检查日期：2026-06-05
> 检查者：Codex（OpenAI）
> 项目状态：Phase 1~6 全部完成，906 测试

---

## 1. 总览

| 维度 | 状态 | 评分 |
|------|------|------|
| 测试 | 904 passed / 2 failed | 🟡 |
| 覆盖率 | 82.56%（目标 ≥75%） | 🟢 |
| Lint（ruff） | 2 errors（docs/ 脚本） | 🟢 |
| 格式（ruff format） | 6 files need reformat | 🟡 |
| 类型检查（mypy） | 1 error（baostock stubs） | 🟢 |
| 依赖规则（import-linter） | 11/11 合约通过 | 🟢 |
| 复杂度（radon） | 平均 B（9.97），无严重违规 | 🟢 |
| 文档同步 | 多处过时 | 🔴 |
| 代码规范 | 3 个文件超 500 行限制 | 🔴 |

---

## 2. 测试详情

### 2.1 失败测试（2 个）

| 测试 | 原因 | 严重性 | 建议 |
|------|------|--------|------|
| `tests/integration/test_cli_e2e.py::TestRunBacktestE2E::test_run_backtest_produces_reports` | PyArrow 在沙箱中读 CPU info 被拒（`sysctlbyname` 权限不足），进程返回 -6 | 低（沙箱环境特有） | 本地跑大概率通过；可加 subprocess 超时/错误处理 |
| `tests/unit/commons/test_logging.py::TestDefaultPath::test_default_log_dir_is_home_qs_logs` | 写 `~/.qs/logs/` 权限被拒 | 低（沙箱环境特有） | 本地跑大概率通过；可 mock 路径 |

**判断：** 两个失败均为沙箱环境权限问题，非代码缺陷。本地环境应全部通过。

### 2.2 覆盖率（82.56%）

整体达标（≥75%），但以下模块覆盖率偏低：

| 模块 | 覆盖率 | 缺口行数 | 说明 |
|------|--------|----------|------|
| `qs/web/rotation_pages.py` | **15%** | 97 | 最大缺口，大量未覆盖路由 |
| `qs/web/data_pages.py` | **40%** | 105 | 数据管理页面路由未覆盖 |
| `qs/web/app.py` | **41%** | 136 | Web 主应用路由多 |
| `qs/web/ml_pages.py` | **67%** | 27 | ML 页面部分路由 |
| `qs/web/factor_pages.py` | **66%** | 34 | 因子页面部分路由 |
| `qs/simulation/paper_engine.py` | **88%** | 9 | 少量边界 |

**`qs/web/` 整体是覆盖率重灾区**（页面路由多、HTML 渲染难测试），但不影响核心域质量。核心域模块覆盖率普遍 >90%。

---

## 3. 代码规范检查

### 3.1 文件超 500 行（违反 PRIN-007）

| 文件 | 行数 | 超出 |
|------|------|------|
| `qs/web/app.py` | **781** | +281 |
| `qs/execution/cli/main.py` | **730** | +230 |
| `qs/reporting/chinese_reporter.py` | **536** | +36 |
| `qs/web/data_pages.py` | **527** | +27 |
| `qs/web/rotation_pages.py` | **509** | +9 |

**风险：** 最大的两个文件（app.py 781行、main.py 730行）已显著超出 PRIN-007 500行限制。

### 3.2 格式问题

以下 6 个文件需要 `ruff format`：

- `docs/generate_manual.py`
- `qs/web/app.py`
- `qs/web/data_pages.py`
- `qs/web/factor_pages.py`
- `qs/web/nav.py`
- `qs/web/rotation_pages.py`

### 3.3 Lint 问题

`docs/generate_manual.py` 有 2 个 lint 问题（import 排序 + 行过长），属于文档生成脚本，不影响生产代码。

### 3.4 MyPy 问题

`qs/market/live_feed.py:59` — baostock 缺少 type stubs。可通过添加 `ignore_missing_imports` override 解决。

---

## 4. 文档与实现偏差（🔴 重点）

### 4.1 decision_log.md — 严重过时

**最后更新：2026-06-02，但项目已演进到 Phase 6。**

以下决策已被实际推翻，但 decision_log.md 仍记录旧值，且无变更记录（§5 为空）：

| 决策编号 | 旧决策 | 实际情况 | 需要更新 |
|----------|--------|----------|----------|
| **DEC-007** | 包管理：pip + requirements.txt | 已切到 **uv + pyproject.toml** | §5 追加变更 |
| **DEC-008** | 数据源：akshare（免费） | 已引入 **BaoStock**（备用） | 更新 |
| **DEC-040** | Web 框架：❌ 不引入 | Phase 6 引入 **FastAPI** | §5 追加变更 |
| **DEC-040** | uv/Poetry：❌ 不引入 | 已使用 **uv** | §5 追加变更 |

### 4.2 architecture.md — 部分过时

§4 完整目录结构仍为 Phase 1 设计，缺少：
- `qs/factor/` 完整子目录
- `qs/ml/` 模块
- `qs/web/` 模块（仅 §14.1 提到但 §4 未更新）
- `qs/simulation/` 模块
- `qs/market/universe.py`、`qs/market/batch_loader.py`
- `qs/execution/optimizer.py`、`qs/execution/batch_runner.py`
- `qs/portfolio/weights.py`
- `qs/backtest/cross_sectional_engine.py`、`qs/backtest/validator.py`
- `qs/strategy/builtin/` 下多个策略文件
- `qs/strategy/indicators/` 下多个指标文件
- `scripts/` 下多个脚本

§5 依赖矩阵仅覆盖 10×10 原始模块，扩展模块仅在 §14.4 概要说明。

§9 技术选型缺少 Phase 4~6 新增依赖（FastAPI、LightGBM、XGBoost、scikit-learn、MLflow、scipy、BaoStock 等）。

### 4.3 README.md — 描述停留在 Phase 1

标题仍写"Phase 1：单品种研究"，但实际已支持：
- 多品种组合投资（Phase 2）
- 模拟盘/实盘架构（Phase 3）
- AI 辅助量化研究（Phase 4）
- 多股截面 ML 选股（Phase 5）
- Web 可视化界面（Phase 6）

目录结构、技术栈、快速开始示例均未更新。

### 4.4 pyproject.toml — 描述过时

```toml
description = "qs — 个人 A 股量化交易系统（Phase 1：单品种研究）"
```

应更新为反映 Phase 1~6 完整状态。

### 4.5 CONTEXT_GUIDE.md — 未反映实际工作流

§3 的 7 步工作流程在每个 Task 都严格执行，但没有记录 Phase 7 的规划。

### 4.6 context/current_task.md — 已无活跃任务

状态为"Phase 1~6 全部完成"，Phase 7 待规划。这是预期状态。

---

## 5. 架构与代码质量

### 5.1 模块依赖（🟢 优秀）

import-linter 11 条合约全部通过，说明架构约束执行到位。Phase 2~6 新增的 factor、ml、web、simulation 模块的依赖规则都有对应合约。

### 5.2 复杂度（🟢 良好）

radon 分析结果：112 个代码块，平均复杂度 B（9.97）。最高复杂度出现在策略类的 `_check_buy/_check_sell` 方法（C 级），属于业务逻辑复杂度的合理范围。

### 5.3 代码规模

| 指标 | 数值 |
|------|------|
| 生产代码 | 17,085 行（118 文件） |
| 测试代码 | ~14,321 行（108 文件） |
| 测试/生产比 | 0.84:1 |
| 测试数 | 906 |
| Sprint 数 | 29 |
| 一级模块 | 15 个 |

---

## 6. 建议优先级

| 优先级 | 事项 | 工作量 |
|--------|------|--------|
| **P0** | 更新 `decision_log.md` §5 变更记录（DEC-007/008/040） | 小 |
| **P0** | 更新 `README.md` 反映 Phase 1~6 完整状态 | 中 |
| **P1** | 更新 `architecture.md` §4 目录结构 | 中 |
| **P1** | 更新 `architecture.md` §5 依赖矩阵为完整 15×15 | 中 |
| **P1** | 更新 `architecture.md` §9 技术选型 | 小 |
| **P2** | 补充 `qs/web/` 测试覆盖率（rotation_pages 15% → ≥60%） | 大 |
| **P2** | 拆分超 500 行文件（app.py、main.py） | 中 |
| **P2** | 修复 mypy baostock stubs 问题 | 小 |
| **P3** | `ruff format` 6 个文件 | 极小 |
| **P3** | 更新 `pyproject.toml` description | 极小 |

---

## 7. 结论

项目核心域质量很高：测试覆盖率 82.56%，依赖规则全部合规，代码复杂度可控。**主要问题集中在文档与实现的同步**——Phase 2~6 快速演进期间，设计文档（特别是 decision_log.md 和 architecture.md §4）没有同步更新。建议在进入 Phase 7 前，优先完成文档同步工作。

---

**报告版本：** v1.0
**下次检查：** 建议 Phase 7 启动前
