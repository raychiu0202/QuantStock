# current_sprint.md — 当前 Sprint 状态

> 本文件反映**当前正在执行的 Sprint**。每个 Sprint 开始时更新一次，期间只更新 Task 状态。

---

## 当前 Sprint：Sprint 2（数据层）

> 来源：roadmap.md §3 / §11
> 目标：能表达 K 线数据、能存储到 Parquet、能从 Parquet 读回来。

### 状态

🟢 **进行中**

### Sprint 2 排班

| Task ID | 名称 | 行数 | 状态 |
|---|---|---|---|
| T2.1.1 | MarketData（frozen dataclass）+ Timeframe 枚举 + 单测 | ~250 | ✅ 完成（2026-06-02） |
| T2.2.1 | StoragePath 路径约定工具 + 单测 | ~150 | ✅ 完成（2026-06-02） |
| T2.2.2 | ParquetStore（写入/读取 Parquet）+ 单测 | ~300 | ✅ 完成（2026-06-02） |
| T2.2.3 | DataValidator（数据完整性校验）+ 单测 | ~250 | ✅ 完成（2026-06-02） |

**Sprint 2 目标：** 存储层完成；能下载、存储、加载 A 股 K 线数据。

**Sprint 2 进度：** 4/4（100%）✅

---

## 历史 Sprint 记录

### Sprint 1（2026-06-02）✅ 完成

9/9 Task 完成。项目骨架 + commons 全部就位。108 个测试全绿，覆盖率 100%。

---

**最后更新：** 2026-06-02
