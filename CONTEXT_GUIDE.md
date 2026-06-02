# CONTEXT_GUIDE.md — 上下文工程使用规范

> 本文件是 AI（与人类协作者）在本项目中工作的**操作手册**。
> 第七阶段（开发执行）开始后，每次开新 Task 前必读。

---

## 0. 一句话总结

> **每次开 Task 前，先读 docs/ + context/；写代码前，先写 spec；写代码时，先写测试。**

---

## 1. 项目目录结构（速查）

```
quantitative/
├── 你是项目总指挥.md         ← 治理规范（最高优先级，永远先读）
├── CONTEXT_GUIDE.md          ← 本文件（操作手册）
│
├── docs/                     ← 设计文档（一次写好，少改）
│   ├── vision.md
│   ├── prd.md
│   ├── domain_model.md
│   ├── architecture.md
│   ├── roadmap.md
│   └── market_research.md
│
├── context/                  ← 工作上下文（每 Task / 每 Sprint 更新）
│   ├── current_task.md       ← 当前在做什么
│   ├── current_sprint.md     ← 当前 Sprint 状态
│   ├── decision_log.md       ← 所有决策的权威记录
│   └── completed_tasks.md    ← 历史任务记录
│
├── qs/                       ← 主代码包（第七阶段开始才创建）
├── tests/                    ← 测试代码
├── data/                     ← 数据存储（git ignore）
├── examples/                 ← Jupyter 示例
│
├── pyproject.toml            ← 项目元信息
├── requirements.txt          ← 运行时依赖
└── requirements-dev.txt      ← 开发依赖
```

---

## 2. 文件优先级（冲突时谁说了算）

```
你是项目总指挥.md         ← 治理规范（最高）
    ↓
docs/vision.md            ← 项目愿景（次高）
    ↓
docs/architecture.md      ← 架构（第三）
    ↓
docs/domain_model.md      ← 领域模型
    ↓
docs/prd.md               ← 需求
docs/roadmap.md           ← 路线图
docs/market_research.md   ← 调研
    ↓
context/decision_log.md   ← 决策日志（汇总以上）
    ↓
context/current_task.md   ← 当前任务（最动态）
context/current_sprint.md
context/completed_tasks.md
```

**规则：** 下层文件若与上层冲突，立即停止，提出问题，等待用户裁决。**禁止自行修改上层文件。**

---

## 3. 第七阶段每个 Task 的标准工作流程（7 步）

> 来源：你是项目总指挥.md §第七阶段

### 第 1 步：分析任务

**必读文件（按顺序）：**
1. `你是项目总指挥.md` —— 检查治理要求（如"未授权不生成代码"）
2. `context/decision_log.md` —— 检查相关决策是否已存在
3. `docs/architecture.md` §3 相关模块定义 + §5 依赖矩阵
4. `docs/domain_model.md` §4 相关领域对象
5. `context/current_task.md` —— 看待办 Task 详情
6. `context/completed_tasks.md` —— 看相关已完成 Task 是否有遗留

**输出：** 在 `current_task.md` 中确认理解，标记"分析完成"。

### 第 2 步：编写 Spec

**输出位置：** 每个 Task 在 `qs/specs/T?.?.?-spec.md`（specs 目录随第七阶段创建）

**Spec 必含：**
- 目标（这个 Task 解决什么问题）
- 输入（参数、数据来源）
- 输出（产出物、文件位置）
- 约束（依赖哪些决策、规则、行数上限）
- 边界条件（异常处理、空输入、超时等）
- 验收标准（与 roadmap.md 一致）

**未确认 Spec 不得编码。**

### 第 3 步：生成测试（TDD）

- 先写测试，测试**应失败**（因为还没实现）
- 测试覆盖：
  - 正常路径（Happy path）
  - 边界条件（空输入、极值、超时）
  - 异常场景（错误输入、依赖失败）
- 测试文件位置：`tests/unit/<module>/test_<file>.py`

### 第 4 步：编写代码

- 让所有测试通过
- 遵守 `docs/architecture.md` §3 的模块依赖规则
- 遵守 `docs/decision_log.md` 所有相关决策
- 单文件 < 500 行（PRIN-007）
- 单函数 < 50 行（PRIN-007）
- 类型标注 + docstring（PRIN-006）

### 第 5 步：执行测试

```bash
pytest tests/ -v --cov=qs --cov-report=term-missing
```

**通过标准：**
- 所有测试 PASS
- 核心域覆盖率 ≥ 80%（DEC-031）
- 整体覆盖率 ≥ 75%（DEC-031）

### 第 6 步：自检

```bash
ruff check .                    # 无 lint 错误
ruff format --check .           # 格式正确
mypy qs/                        # 核心域 strict（DEC-026）
lint-imports                    # 依赖规则无违反（DEC-025）
radon cc qs/ -a                 # 圈复杂度检查
```

任何一项不通过，回到第 4 步修复。

### 第 7 步：输出总结

**必做：**
1. 更新 `context/current_task.md`：标记完成，准备下一个 Task
2. 追加 `context/completed_tasks.md` 一条记录
3. 更新 `context/current_sprint.md` 中该 Task 状态为 ✅

**可选：**
- 如有决策变更，追加 `context/decision_log.md` §5
- 如发现架构问题，**停止**，提出问题，等待用户裁决（禁止自行修改 architecture.md）

---

## 4. 防止 AI 跑偏机制

> 来源：你是项目总指挥.md §防止AI跑偏机制

### 4.1 强制检查清单

每次开始 Task 前，AI 必须自问：

| # | 检查项 | 通过标准 |
|---|---|---|
| C1 | 是否读过 `architecture.md` 相关章节？ | 能复述模块职责与依赖规则 |
| C2 | 是否读过 `domain_model.md` 相关领域对象？ | 能复述对象边界（不做什么） |
| C3 | 是否读过 `decision_log.md` 相关决策？ | 列出与 Task 相关的 DEC-XXX 编号 |
| C4 | 是否读过 `current_task.md` 当前任务详情？ | 能复述验收标准 |
| C5 | 是否读过 `completed_tasks.md` 相关历史？ | 列出可能影响本 Task 的历史决策 |

### 4.2 触发停止的条件（红线）

遇到以下任一情况，**立即停止**，向用户提问：

| # | 红线 |
|---|---|
| R1 | 发现需要修改 `docs/architecture.md` 或 `docs/domain_model.md` |
| R2 | 发现需要新增 / 删除需求（违反 prd.md） |
| R3 | 发现需要变更 `decision_log.md` 中的已有决策 |
| R4 | 发现 Task 实际行数可能超过 500 行（需要拆分） |
| R5 | 发现需要违反 §5 模块依赖矩阵 |
| R6 | 发现 Task 之间出现意外耦合（违反单一职责） |
| R7 | 测试反复失败，根因不明 |
| R8 | 需要引入 docs/architecture.md §9.3 明确排除的依赖 |

### 4.3 禁止行为

| # | 禁止 |
|---|---|
| B1 | 禁止自行修改架构 |
| B2 | 禁止自行增加需求 |
| B3 | 禁止自行删除需求 |
| B4 | 禁止一次开发多个 Task（一次一个） |
| B5 | 禁止跳过 Spec 直接编码 |
| B6 | 禁止跳过测试直接编码 |
| B7 | 禁止为了快速完成而牺牲架构一致性 |
| B8 | 禁止生成未经授权的业务代码（用户未说"开始开发"前） |

---

## 5. 上下文文件维护规则

### 5.1 current_task.md

- **更新时机：** 每个 Task 开始时（标记 "in_progress"）、完成时（标记 "completed" 并移到 completed_tasks.md）
- **维护者：** AI
- **保留：** 当前 Task 的 Spec 链接、进度、问题

### 5.2 current_sprint.md

- **更新时机：** Sprint 开始时（规划）、每个 Task 完成时（状态变更）
- **维护者：** AI

### 5.3 decision_log.md

- **更新时机：** 用户做出新决策时；用户撤销旧决策时
- **维护者：** AI 在用户授权下追加
- **禁止：** 修改已有条目（只能追加新条目或在 §5 撤销）

### 5.4 completed_tasks.md

- **更新时机：** 每个 Task 完成时（追加，不修改）
- **维护者：** AI

---

## 6. 决策变更流程

> 当需要变更 `decision_log.md` 中已存在的决策时。

**步骤：**
1. **停止**当前 Task
2. 在 `current_task.md` 中记录"卡住原因：需要变更 DEC-XXX"
3. 向用户提出问题，说明：
   - 当前决策是什么
   - 为什么需要变更
   - 变更影响范围
   - 建议的新决策
4. 等待用户裁决
5. 用户同意后：
   - 在 `decision_log.md` §5 追加变更记录（注明撤销哪条旧条目）
   - 在 §1 中追加新决策条目（不删除旧条目）
   - 更新相关 docs/ 文件（如 architecture.md）的对应章节
6. 恢复 Task 开发

---

## 7. 给 AI 的最后叮嘱

> 这是项目的"灵魂"，请反复阅读。

1. **设计优先于编码** —— 不读 docs/ 不写代码
2. **规范优先于实现** —— 不读 decision_log.md 不写代码
3. **测试优先于功能** —— 不写测试不写功能
4. **验证优先于交付** —— 不自检不算完成
5. **任何时候都不为了快速完成任务而牺牲架构一致性**

---

**文档版本：** v1.0
**最后更新：** 2026-06-02
