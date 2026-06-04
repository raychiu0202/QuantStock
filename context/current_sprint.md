# current_sprint.md — 当前 Sprint 状态

> 本文件反映**当前正在执行的 Sprint**。每个 Sprint 开始时更新一次，期间只更新 Task 状态。

---

## 当前 Sprint：Phase 6 Sprint 5（收尾）✅ 完成

> 目标：统一导航 + 数据管理页面 + Walk-forward 滚动训练，Phase 5~6 全部收官。

### 状态

✅ **已完成**

### Phase 6 总览（1 Sprint）

| Sprint | 交付 | 测试数 | 状态 |
|---|---|---|---|
| S5 | 统一导航 + 数据管理页面 + Walk-forward | 906 | ✅ |

### 核心交付

- **统一导航栏**：`qs/web/nav.py` — 所有 Web 页面共用导航 + CSS
- **数据管理页面**：`/data` — 已下载标的列表 + 存储统计
- **Walk-forward 模式**：`CrossSectionalEngine(walk_forward=True)` — 消除前视偏差
- **CLI 命令**：`qs run-rotation --walk-forward --train-window 120`
- **Walk-forward 测试**：3 个新增测试验证滚动训练逻辑

**测试：** 906 全绿，ruff + mypy + import-linter 全通过。

---

## Phase 5 Sprint 记录

### Phase 5 Sprint（2026-06-04）✅ 完成

- **UniverseManager**：HS300/ZZ500 成分股获取 + 面板数据构建
- **FactorPipeline.load_panel()**：多股因子 + close 面板数据
- **CrossSectionalEngine**：多股截面轮动回测引擎（预训练 + Walk-forward 双模式）
- **CLI**：`qs run-rotation` 命令
- **测试**：12 个新增测试（含 3 个 Walk-forward）

---

## Phase 6 Sprint 记录

### Phase 6 Sprint（2026-06-04）✅ 完成

- **Web 界面**：首页 + 回测 + 对比 + 行情 + 模拟盘（FastAPI）
- **因子页面**：IC 分析 + 分层 + 相关性 + HTML 报告
- **ML 页面**：训练 + 预测 + 选股结果展示
- **统一导航**：`qs/web/nav.py` 共享导航栏
- **数据管理**：`/data` 展示已下载标的 + 存储统计
- **Walk-forward**：滚动训练消除前视偏差

---

## 历史 Sprint 记录

### Phase 4 Sprint 4（2026-06-04）✅ 完成

实验追踪 + CLI + 集成测试。824 测试全绿。

### Phase 3 Sprint 7（2026-06-04）✅ 完成

7/7 Sprint 完成。统一回测/实盘架构就位。693 测试全绿。

### Phase 2 Sprint 6（2026-06-04）✅ 完成

3/3 Task 完成。用户手册+设计说明+集成测试就位。531 测试全绿。

### Phase 2 Sprint 4（2026-06-03）✅ 完成

3/3 Task 完成。组合报告+CLI+E2E 测试就位。497 测试全绿。

### Phase 2 Sprint 3（2026-06-03）✅ 完成

3/3 Task 完成。相关性+归因+组合评估就位。465 测试全绿。

### Phase 2 Sprint 2（2026-06-03）✅ 完成

3/3 Task 完成。组合风控+行业分类就位。417 测试全绿。

### Phase 2 Sprint 1（2026-06-03）✅ 完成

4/4 Task 完成。MultiDataFeed+PortfolioStrategy+引擎扩展就位。381 测试全绿。

### Phase 1 Sprint 7（2026-06-03）✅ 完成

4/4 Task 完成。CLI + 集成测试就位。306 测试全绿。

### Phase 1 Sprint 6（2026-06-03）✅ 完成

4/4 Task 完成。报告+应用编排就位。296 测试全绿。

### Phase 1 Sprint 5（2026-06-03）✅ 完成

5/5 Task 完成。策略+引擎就位。278 测试全绿。

### Phase 1 Sprint 4（2026-06-03）✅ 完成

7/7 Task 完成。撮合+风控+指标就位。250 测试全绿。

### Phase 1 Sprint 3（2026-06-02）✅ 完成

4/4 Task 完成。数据加载+持仓账户就位。212 测试全绿。

### Phase 1 Sprint 2（2026-06-02）✅ 完成

4/4 Task 完成。存储层全部就位。157 测试全绿。

### Phase 1 Sprint 1（2026-06-02）✅ 完成

9/9 Task 完成。项目骨架 + commons 全部就位。108 测试全绿。

---

**最后更新：** 2026-06-04（Phase 6 完成，906 测试全绿）
