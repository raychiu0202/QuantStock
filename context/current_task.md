# current_task.md — 当前任务

> 本文件反映**当前正在执行的 Task**。
> 第七阶段每开始一个新 Task，AI 必须先更新本文件，再开始实际工作。

---

## 当前任务

### T2.2.3 — DataValidator（数据完整性校验）+ 单测

| 项 | 内容 |
|---|---|
| **Task ID** | T2.2.3 |
| **Epic** | E2（数据层） |
| **Feature** | F2.2（存储层） |
| **行数估算** | ~250 行 |
| **依赖** | T2.2.2 ✅ |
| **优先级** | P0 |
| **来源** | roadmap §3 / architecture §5 |

**目标：** 实现 DataValidator，检测空值、价格异常（high<low 等）、缺失交易日。


---

## 任务执行流程（每个 Task 必走 7 步）

> 来源：你是项目总指挥.md §第七阶段 + CONTEXT_GUIDE.md

每个 Task 严格按以下顺序执行：

1. **分析任务** —— 阅读 docs/ 与 context/，理解上下文与约束
2. **编写 Spec** —— 输出 `spec.md`（目标 / 输入 / 输出 / 约束 / 边界 / 验收）
3. **生成测试** —— TDD：先写测试，测试应失败
4. **编写代码** —— 让测试通过
5. **执行测试** —— 运行 pytest，确保通过 + 覆盖率达标
6. **自检** —— ruff / mypy / 行数 / 复杂度检查
7. **输出总结** —— 更新 `current_task.md` 与 `completed_tasks.md`

详细规范见 `CONTEXT_GUIDE.md`。

---

## 历史任务记录

*（每完成一个 Task，将摘要追加到 `completed_tasks.md`）*

---

**最后更新：** 2026-06-02
