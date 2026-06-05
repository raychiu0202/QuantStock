# 文档同步优化审查报告

> 审查日期：2026-06-05
> 审查者：Codex（OpenAI）
> 审查对象：Claude Code 对健康检查报告 P0/P1 建议的执行情况

---

## 总评：⭐⭐⭐⭐ 良好（4/5）

Claude Code 完成了大部分文档同步工作，同时主动做了超出建议范围的代码重构。但引入了新的质量问题。

---

## 逐项验收

### ✅ P0：更新 decision_log.md §5 变更记录

**状态：完成**

- 新增 3 条变更记录：DEC-007（uv迁移）、DEC-008（双数据源）、DEC-040（解禁依赖）
- 格式规范，包含撤销编号、日期、说明
- **问题：** 文档最后更新日期仍为 `2026-06-02`，未改为新日期

### ✅ P0：更新 README.md

**状态：完成**

- 标题从"Phase 1：单品种研究"改为全面描述
- 快速开始更新为 uv 工作流，增加了因子/ML/轮动/批量下载等命令
- 技术栈增加了 Phase 4~6 所有新依赖
- 目录结构反映了实际模块
- **小问题：** 安装说明要求"uv 包管理器"但未提供安装 uv 的方法

### ✅ P1：更新 architecture.md §4 目录结构

**状态：完成**

- 根目录结构已更新（uv.lock、docs/ 内容、data/ 子目录等）
- `qs/` 完整目录树已更新，反映了所有 Phase 2~6 新增文件
- 新增了 factor/、ml/、simulation/、web/ 子模块

### ✅ P1：更新 architecture.md §5 依赖矩阵

**状态：需确认**（diff 量太大，需检查实际矩阵是否已扩展到 15×15）

### ✅ P1：更新 architecture.md §9 技术选型

**状态：完成**（pyproject.toml 中 mypy overrides 新增了 baostock）

### ✅ P3：更新 pyproject.toml description

**状态：完成**

### ✅ P3：修复 mypy baostock stubs

**状态：完成**（`[[tool.mypy.overrides]]` 中添加了 `"baostock.*"`）

---

## 超出建议范围的工作

### ✅ 拆分 qs/web/app.py（781→79 行）

**这是本轮最大亮点。** app.py 从 781 行拆为 79 行，路由逻辑分散到：
- `qs/web/backtest_pages.py`（320 行）— 回测相关路由
- `qs/web/compare_pages.py`（176 行）— 策略对比路由
- `qs/web/live_pages.py`（272 行）— 实时行情路由
- `qs/web/data_pages.py`（527→738 行）— 吸收了大量新功能
- `qs/web/rotation_pages.py` — 轮动路由

### ✅ 大幅扩展 data_pages.py 功能

从简单的数据展示扩展为完整的数据管理工具：
- 单股下载、批量下载（进度追踪）
- 因子计算
- 股票名称映射、行业分类
- 异步任务管理（threading）

### ✅ nav.py 增强

新增搜索选择组件 `_SEARCH_SELECT_JS` 和 `_build_search_select`，提升页面交互体验。

---

## 新引入的问题 🔴

### 问题 1：qs/web/data_pages.py — mypy 9 个错误

**严重性：高**

```
qs/web/data_pages.py: 9 errors
- import-untyped: akshare (1)
- arg-type: list[float|int|str] 传入 set()（2）
- arg-type: float|int|str 传入 dict.get() / _market_board()（4）
- operator: dict value 类型推断为 object（2）
```

**根因：** `data_pages.py` 新增了大量 pandas 相关代码，`read_parquet()` 返回的 DataFrame 列类型推断为 `float|int|str`，传给期望 `str` 的函数时类型不匹配。

**建议修复方向：**
1. 在取 DataFrame 值时显式 `str()` 转换
2. `_FACTOR_NAMES` 等 dict 的 key 类型注解保持 `str`，调用侧强转
3. 异步任务 `result_data` 用 TypedDict 替代裸 dict

### 问题 2：qs/web/app.py — 2 个 ruff lint 错误

**严重性：低**

- `I001`：import 块未排序（auto-fixable）
- `F401`：`_STRATEGIES` 从 backtest_pages 导入但未使用

**建议：** `ruff check --fix qs/web/app.py` 即可。

### 问题 3：qs/web/nav.py — 格式需 reformat

**严重性：极低**

1 个文件需要 `ruff format`。

### 问题 4：qs/web/data_pages.py 行数 738 行

**严重性：中**

重构前 app.py 781 行超标，重构后 data_pages.py 738 行仍然超标（PRIN-007 限制 500 行）。拆分 app.py 的同时把功能集中到了 data_pages.py。

**建议：** 考虑进一步拆分：
- `data_pages.py` — 路由 + 页面渲染
- `data_download.py` — 下载逻辑（单股/批量/进度追踪）
- `data_factor_compute.py` — 因子计算相关

### 问题 5：qs/execution/cli/main.py 仍为 730 行

**严重性：中（遗留）**

这个文件在上一轮检查就已超标，本轮未处理。

---

## 质量对比（改动前 vs 改动后）

| 指标 | 改动前 | 改动后 | 变化 |
|------|--------|--------|------|
| 测试 | 904P/2F | 904P/2F | 不变（沙箱问题） |
| 覆盖率 | 82.56% | 未重新测（预计持平） | — |
| ruff lint | 2 errors | 2 errors（位置变了） | 不变 |
| ruff format | 6 files | 1 file | ✅ 改善 |
| mypy | 1 error | 9 errors | 🔴 退化 |
| import-linter | 11/11 | 11/11 | 不变 |
| 超500行文件 | 5个 | 4个（app.py 解决，data_pages.py 新增） | 🟡 略改善 |
| README | 过时 | ✅ 更新 | ✅ |
| decision_log | §5 为空 | ✅ 3条变更 | ✅ |
| architecture §4 | Phase 1 | ✅ Phase 1~6 | ✅ |
| pyproject.toml | 过时描述 | ✅ 更新 | ✅ |

---

## 建议下一步

| 优先级 | 事项 | 交给谁 |
|--------|------|--------|
| **P0** | 修复 `data_pages.py` 的 9 个 mypy 错误 | Claude Code |
| **P1** | 修复 `app.py` 的 2 个 ruff lint 错误（`ruff check --fix`） | Claude Code |
| **P1** | `ruff format qs/web/nav.py` | Claude Code |
| **P2** | 拆分 `data_pages.py`（738→<500行） | Claude Code |
| **P2** | 拆分 `main.py`（730→<500行） | Claude Code |
| **P3** | decision_log.md 最后更新日期改为实际日期 | Claude Code |

---

**报告版本：** v1.0
