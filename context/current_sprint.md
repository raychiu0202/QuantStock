# current_sprint.md — 当前 Sprint 状态

> 本文件反映**当前正在执行的 Sprint**。每个 Sprint 开始时更新一次，期间只更新 Task 状态。

---

## 当前 Sprint：Sprint 3（数据加载 + 持仓账户）

> 来源：roadmap.md §3 / §11
> 目标：能从 Parquet 加载数据做前复权；能从 akshare 下载数据（mock 测试）；定义持仓和账户。

### 状态

🟢 **进行中**

### Sprint 3 排班

| Task ID | 名称 | 行数 | 状态 |
|---|---|---|---|
| T2.3.1 | DataFeed 抽象 + ParquetDataFeed（复权 + 停牌过滤）+ 单测 | ~400 | ✅ 完成（2026-06-02） |
| T2.3.2 | AkshareDataLoader（下载 + 复权因子 + 校验 + 存储）+ 单测 | ~350 | ✅ 完成（2026-06-02） |
| T3.1.1 | Position（apply_trade / update_market_price）+ 单测 | ~350 | ✅ 完成（2026-06-02） |
| T3.1.2 | EquitySnapshot + Portfolio（聚合根）+ 单测 | ~400 | ✅ 完成（2026-06-02） |

**Sprint 3 目标：** 数据加载层 + 持仓账户完成；能从 Parquet 读数据做前复权；能模拟 akshare 下载。

**Sprint 3 进度：** 4/4（100%）✅

---

## 历史 Sprint 记录

### Sprint 2（2026-06-02）✅ 完成

4/4 Task 完成。存储层全部就位。157 测试全绿。

### Sprint 1（2026-06-02）✅ 完成

9/9 Task 完成。项目骨架 + commons 全部就位。108 个测试全绿，覆盖率 100%。

---

**最后更新：** 2026-06-02
