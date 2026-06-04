# current_sprint.md — 当前 Sprint 状态

> 本文件反映**当前正在执行的 Sprint**。每个 Sprint 开始时更新一次，期间只更新 Task 状态。

---

## 当前 Sprint：Phase 4 Sprint 4（收尾）✅ 完成

> 目标：实验追踪 + CLI + 集成测试，Phase 4 全部 4 个 Sprint 收官。

### 状态

✅ **已完成**

### Phase 4 总览（4 Sprint）

| Sprint | 交付 | 测试数 | 状态 |
|---|---|---|---|
| S1 | Factor Engine（14 因子 + Engine + Store） | 806 | ✅ |
| S2 | Factor Analysis（IC/分层/相关性/报告） | 824 | ✅ |
| S3 | ML Stock Scoring（训练/预测/MLScoringStrategy） | 824 | ✅ |
| S4 | Tracking + CLI + 集成测试 | 824 | ✅ |

### 核心交付

- **Factor 引擎**：Factor ABC + 14 个 A 股因子 + FactorEngine + FactorStore
- **因子分析**：IC/IR 分析 + 分层回测 + 因子相关性 + 冗余检测 + HTML 报告
- **ML 选股**：LightGBM/XGBoost 训练/预测 + 时序防泄露切分 + 特征重要性
- **MLScoringStrategy**：ML→Strategy 唯一适配器
- **ExperimentTracker**：MLflow 封装（本地 SQLite）
- **CLI 命令**：`qs factor compute/analyze` + `qs ml train/predict/backtest`
- **集成测试**：因子管道 + ML 管道全流程 E2E

**测试：** 824 全绿，ruff + mypy（1 遗留） + import-linter（11/11）全通过。

### 新增依赖

```
scipy>=1.17.1, lightgbm>=4.0, xgboost>=2.0, scikit-learn>=1.3, joblib>=1.3, mlflow>=2.8
```

---

## 历史 Sprint 记录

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

**最后更新：** 2026-06-04（Phase 4 完成）
