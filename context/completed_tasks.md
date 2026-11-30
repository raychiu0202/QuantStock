# completed_tasks.md — 已完成任务

> 每完成一个 Task，AI 必须在此文件追加一条记录（不修改历史记录）。
> 与 `current_task.md` 配合：current_task 看"现在"，completed_tasks 看过去。

---

## 记录格式

```
### T?.?.? — 任务名称（完成日期 YYYY-MM-DD）

- **Task ID:** T?.?.?
- **Epic / Feature:** E? / F?.?
- **行数:** 实际行数（生产代码 / 测试代码）
- **测试覆盖率:** X%
- **关键产出:** 简述 1~3 行
- **遇到的偏差 / 决策变更:** 无 / 简述
- **关联文件:** 列出新增 / 修改的关键文件
```

---

## 已完成任务列表

### T1.1.1 — 项目骨架与依赖配置（完成日期 2026-06-02）

- **Task ID:** T1.1.1
- **Epic / Feature:** E1（项目基础设施）/ F1.1（项目骨架）
- **行数:** 136 行（含 spec、smoke test、配置文件）
  - 生产代码：6 行（qs/__init__.py）
  - 配置文件：90 行（pyproject.toml + requirements*.txt）
  - 测试代码：40 行（tests/test_smoke.py）
  - Spec：139 行（不计入代码总量）
- **测试覆盖率:** N/A（冒烟测试，无业务逻辑）
- **关键产出:**
  - 建立项目骨架（pyproject.toml PEP 621 合规）
  - 锁定 9 个运行时依赖 + 8 个开发依赖
  - 创建 qs 顶层包（version 0.1.0）
  - 创建 qs/specs/ 目录与第 1 份 spec
- **遇到的偏差 / 决策变更:** 无重大偏差。一处颗粒度细化：qs/__init__.py 纳入本 Task（原计划在 T1.1.2），原因：pip install -e . 验收隐含要求包存在。已写入 spec §1。
- **关联文件:**
  - 新增：`pyproject.toml`
  - 新增：`requirements.txt`
  - 新增：`requirements-dev.txt`
  - 新增：`qs/__init__.py`
  - 新增：`qs/specs/T1.1.1-spec.md`
  - 新增：`tests/test_smoke.py`
- **环境整理:** 用户在本 Task 期间整理 Python 环境：
  - 安装 brew python@3.12（保留 python@3.14 因 mlx/ollama 依赖）
  - 创建本项目专用 venv（~/Documents/projects/quantitative/.venv/）
  - 误判修正：~/.browser-use-env 经核查是用户在用的环境（含 anthropic SDK + browser-use 工具），**不删除**
- **冒烟测试:** 3 个测试全部通过（test_qs_package_importable / test_runtime_dependencies_importable / test_dev_dependencies_importable）

---

### T1.1.2 — qs 包结构骨架（完成日期 2026-06-02）

- **Task ID:** T1.1.2
- **Epic / Feature:** E1（项目基础设施）/ F1.1（项目骨架）
- **行数:** 193 行（含测试）
  - 生产代码：95 行（14 个 __init__.py 含职责 docstring）
  - 测试代码：58 行（tests/unit/test_package_structure.py）
  - Spec：117 行（不计入代码总量）
- **测试覆盖率:** 100%（32 个测试全通过，含 T1.1.1 的 3 个冒烟测试）
- **关键产出:**
  - 创建 qs/ 下 10 个一级子包 + 4 个嵌套子包（共 14 个）
  - 每个 __init__.py 含模块职责 docstring（标注可依赖与不可依赖的模块）
  - 创建 tests/unit/ 目录与第一份参数化测试
  - 创建 .gitignore（提前为 git 做准备）
- **遇到的偏差 / 决策变更:** roadmap 估算 ~30 行偏少，实际 95 行（每个 __init__.py 5~9 行 docstring）。属于估算偏差，不需要变更决策，仍在 200~500 行 Task 预算内。
- **关联文件:**
  - 新增：`qs/{commons,market,storage,strategy,portfolio,broker,risk,backtest,reporting,execution}/__init__.py`（10 个）
  - 新增：`qs/market/loaders/__init__.py`、`qs/strategy/{indicators,builtin}/__init__.py`、`qs/execution/cli/__init__.py`（4 个）
  - 新增：`tests/unit/test_package_structure.py`
  - 新增：`qs/specs/T1.1.2-spec.md`
  - 新增：`.gitignore`
- **质量检查:** ruff lint ✅ / ruff format ✅ / mypy ✅ / 单文件最大 9 行（远低于 500 行上限）
- **Git 提交:** 用户在本 Task 后 git init + 推送到 https://github.com/raychiu0202/quantitative (commit 9c23d32)。同时配置了全局 git 身份：raychiu0202 + GitHub noreply 邮箱。

---

### T1.1.3 — ruff + mypy + pre-commit 配置（完成日期 2026-06-02）

- **Task ID:** T1.1.3
- **Epic / Feature:** E1（项目基础设施）/ F1.1（项目骨架）
- **行数:** 275 行（含测试与 spec，符合 200~500 行预算）
  - 配置：122 行（pyproject.toml 追加 ruff/mypy 节）+ 44 行（.pre-commit-config.yaml）
  - 测试：109 行（tests/unit/test_lint_config.py，8 个测试）
  - Spec：187 行（不计入代码总量）
- **测试覆盖率:** 100%（40 个测试全通过：3 + 29 + 8）
- **关键产出:**
  - pyproject.toml 追加 `[tool.ruff]` / `[tool.ruff.lint]` / `[tool.ruff.format]` 配置
  - pyproject.toml 追加 `[tool.mypy]` 与核心域 strict overrides（DEC-026 落地）
  - 创建 .pre-commit-config.yaml（pre-commit-hooks + ruff + mypy）
  - 创建 tests/unit/test_lint_config.py（8 个配置结构测试）
- **遇到的偏差 / 决策变更:**
  - 偏差 1：ruff 第一次运行报 `tests/test_smoke.py` 有 2 个 import 排序错误（I001），用 `ruff check --fix` 自动修复
  - 偏差 2：ruff format 报 `test_lint_config.py` 需要重排格式，用 `ruff format` 自动修复
  - 偏差 3：mypy 警告 "unused section: tests.*"——因为只对 qs/ 跑 mypy，tests 的 override 是死代码，已删除
  - 端到端 pre-commit 验证：受网络（SSL_ERROR_SYSCALL 访问 github.com 不稳）阻塞，配置正确性已由单元测试保证；待网络恢复后用户可手动跑 `pre-commit run --all-files` 完整验证
- **关联文件:**
  - 修改：`pyproject.toml`（+60 行 ruff/mypy 配置）
  - 修改：`tests/test_smoke.py`（ruff 自动排序 imports）
  - 新增：`.pre-commit-config.yaml`
  - 新增：`qs/specs/T1.1.3-spec.md`
  - 新增：`tests/unit/test_lint_config.py`
- **质量检查:**
  - ruff check ✅ / ruff format ✅ / mypy qs/ ✅
  - pre-commit install ✅（已写入 .git/hooks/pre-commit）
  - pre-commit run --all-files ⚠️ 受网络阻塞，配置已通过单元测试验证
- **遗留事项:**
  - 网络恢复后执行 `pre-commit run --all-files` 完整验证（首次会下载 hook 环境）
  - 未来 T1.3.2 配置 import-linter 时，可与 pre-commit 集成

---

### T1.2.1 — Clock 抽象 + SystemClock + SimulatedClock + 单测（完成日期 2026-06-02）

- **Task ID:** T1.2.1
- **Epic / Feature:** E1（项目基础设施）/ F1.2（横切关注点 commons）
- **行数:** 372 行（含测试，超预算 +49%——主因类型注解与完整 docstring 投入；仍在 200~500 行 Task 预算内）
  - 生产代码：149 行（qs/commons/clock.py）
  - 测试代码：223 行（tests/unit/commons/test_clock.py，17 个测试）
  - Spec：233 行（不计入代码总量）
- **测试覆盖率:** 100%（30/30 statements，远超 ≥ 90% 验收）
- **关键产出:**
  - 实现 `Clock` 抽象基类 + `SystemClock`（真实时钟）+ `SimulatedClock`（模拟时钟）
  - 接口：`now() -> datetime` / `advance_to(dt) -> None`
  - 严格单调递增校验、timezone-aware 强制、naive datetime 拒绝
  - 时区默认 Asia/Shanghai（RULE-009），构造参数 `tz` 可覆盖
- **遇到的偏差 / 决策变更:**
  - 偏差 1（TDD 过程中的正常修正）：首轮 3 个测试 FAIL——2 个是测试正则没匹配中文错误消息、1 个是测试断言用 `replace(tzinfo=UTC)` 而非 `astimezone(UTC)` 比较时刻；属测试断言写法问题，修测试不修实现
  - 偏差 2：ruff lint 报 2 个小问题（unused `timezone` import / unused `loaded` 变量），用 Edit 工具修复 + ruff format 自动重排
  - 决策 N-1（Spec §10 已说明）：不 re-export 到 `qs/commons/__init__.py`，保持 T1.1.2 风格；T1.2.* 收尾时再统一决定
- **关联文件:**
  - 新增：`qs/commons/clock.py`
  - 新增：`tests/unit/commons/__init__.py`
  - 新增：`tests/unit/commons/test_clock.py`
  - 新增：`qs/specs/T1.2.1-spec.md`
- **质量检查:**
  - ruff check ✅ / ruff format ✅ / mypy qs/ ✅（16 source files，无 unused section 警告）
  - pytest 全仓 ✅（57 个测试：T1.1.* 40 个 + T1.2.1 17 个）
  - 覆盖率 100% / 单函数最大 ~12 行 / 单文件 149 行（均远低于上限）

---

### T1.2.2 — loguru 包装的 get_logger() + 单测（完成日期 2026-06-02）

- **Task ID:** T1.2.2
- **Epic / Feature:** E1（项目基础设施）/ F1.2（横切关注点 commons）
- **行数:** 313 行（含测试，超预算 +108%——同 T1.2.1 模式：docstring 与测试断言投入）
  - 生产代码：90 行（qs/commons/logging.py）
  - 测试代码：223 行（tests/unit/commons/test_logging.py，13 个测试）
  - Spec：185 行（不计入代码总量）
- **测试覆盖率:** 100%（17/17 statements）
- **关键产出:**
  - 实现 `get_logger(name, *, log_dir=None)` 日志工厂
  - 基于 `loguru.logger.bind(name=name)` 创建带独立 sink 的子 logger
  - 控制台 sink：stderr，INFO+，彩色格式，含 `[name]` 标签
  - 文件 sink：`{log_dir}/{name}.log`，DEBUG+，按日轮转，保留 30 天，UTF-8
  - 默认路径 `~/.qs/logs/`（跨平台，architecture §10）
  - `log_dir` 不存在时自动 `mkdir(parents=True)`
- **遇到的偏差 / 决策变更:**
  - 偏差 1：loguru 不导出 `Logger` 类——测试中用 `type(logger)` 动态获取类型
  - 偏差 2：mypy 不认可 `type(logger)` / `loguru._logger.Logger` 作为返回类型注解——commons 非严格模式，省略返回类型注解（函数签名其余参数已完整注解）
  - 偏差 3：ruff 报 E402（import 中间有赋值语句）——重构为 import 全部在前，`LoggerType = type(...)` 放在 import 之后
- **关联文件:**
  - 新增：`qs/commons/logging.py`
  - 新增：`tests/unit/commons/test_logging.py`
  - 新增：`qs/specs/T1.2.2-spec.md`
- **质量检查:**
  - ruff check ✅ / ruff format ✅ / mypy qs/ ✅（17 source files）
  - pytest 全仓 ✅（70 个测试）
  - 覆盖率 100% / 单文件 90 行 < 500 / 单函数 ~25 行 < 50

---

### T1.2.3 — Settings（pydantic-settings）+ 单测（完成日期 2026-06-02）

- **Task ID:** T1.2.3
- **Epic / Feature:** E1 / F1.2
- **行数:** 246 行（含测试，符合 ~200 预算）
  - 生产代码：81 行（qs/commons/config.py）
  - 测试代码：165 行（tests/unit/commons/test_config.py，12 个测试）
  - Spec：129 行（不计入代码总量）
- **测试覆盖率:** 100%（15/15 statements）
- **关键产出:**
  - 实现 `Settings(BaseSettings)` 配置类，4 个配置项：data_dir / log_dir / timezone / log_level
  - 优先级：显式传参 > 环境变量（QS_ 前缀）> TOML 文件（qs.toml）> 默认值
  - 注册 `TomlConfigSettingsSource`（pydantic-settings 2.14 要求显式注册）
- **遇到的偏差 / 决策变更:**
  - 偏差 1：pydantic-settings 2.14 没有 `DefaultSettingsSource`——从 import 和 `settings_customise_sources` 返回值中移除
  - 偏差 2：`toml_file` 不能作为构造参数传入（pydantic 视为 extra field 并拒绝）——测试改为 `monkeypatch.chdir(tmp_path)` 配合 `qs.toml` 文件
  - 偏差 3：mypy override 检查——`settings_customise_sources` 参数类型需用 `PydanticBaseSettingsSource` 而非具体子类
- **关联文件:**
  - 新增：`qs/commons/config.py`
  - 新增：`tests/unit/commons/test_config.py`
  - 新增：`qs/specs/T1.2.3-spec.md`
- **质量检查:**
  - ruff check ✅ / ruff format ✅ / mypy qs/ ✅（18 source files）
  - pytest 全仓 ✅（82 个测试）
  - 覆盖率 100% / 单文件 81 行

---

### T1.2.4 — 共享类型（Money、Percentage、Symbol、Lots）（完成日期 2026-06-02）

- **Task ID:** T1.2.4
- **Epic / Feature:** E1 / F1.2
- **行数:** 220 行（含测试，符合 ~200 预算）
  - 生产代码：86 行（qs/commons/types.py）
  - 测试代码：134 行（tests/unit/commons/test_types.py，18 个测试）
  - Spec：95 行
- **测试覆盖率:** 100%（37/37）
- **关键产出:**
  - `Symbol = NewType("Symbol", str)` — 标的代码
  - `Percentage = NewType("Percentage", float)` — 百分比
  - `Lots` frozen dataclass — 手数（1手=100股，RULE-001），含 `shares` 属性
  - `Money` frozen dataclass — 金额，含 `+` / `-` / `*` 运算，非负校验
- **遇到的偏差 / 决策变更:** 无重大偏差
- **关联文件:**
  - 新增：`qs/commons/types.py`
  - 新增：`tests/unit/commons/test_types.py`
  - 新增：`qs/specs/T1.2.4-spec.md`
- **质量检查:**
  - ruff ✅ / format ✅ / mypy ✅（19 source files）
  - pytest 全仓 ✅（100 个测试——首次破百）
  - 覆盖率 100% / 单文件 86 行

---

### T1.3.1 — pytest 配置 + conftest.py + pytest-cov（完成日期 2026-06-02）

- **Task ID:** T1.3.1
- **行数:** 71 行（纯配置/测试，无生产代码）
- **测试:** 104 个全绿（含新增 4 个配置验证测试）
- **关键产出:**
  - pyproject.toml 追加 [tool.pytest.ini_options] / [tool.coverage.run] / [tool.coverage.report]
  - 创建 tests/conftest.py（project_root / tmp_data_dir fixture）
  - 创建 tests/unit/conftest.py
  - 覆盖率门槛 fail_under=75 生效（实际 100%）
- **质量:** ruff ✅ / mypy ✅ / pytest ✅

---

### T1.3.2 — import-linter 配置（完成日期 2026-06-02）

- **Task ID:** T1.3.2
- **行数:** 67 行（配置 + 测试，无新增生产代码）
- **关键产出:**
  - pyproject.toml 追加 [tool.importlinter] + 8 个 forbidden contracts
  - 覆盖 architecture.md §5 全部依赖规则
  - `lint-imports` 命令 8/8 KEPT
  - 新增 tests/unit/test_import_lint_config.py（4 个配置验证测试）
- **质量:** ruff ✅ / mypy ✅ / pytest ✅（108 个）

---

### T2.1.1 — MarketData（frozen dataclass）+ Timeframe 枚举 + 单测（完成日期 2026-06-02）

- **Task ID:** T2.1.1
- **Epic / Feature:** E2 / F2.1
- **行数:** 168 行（含测试，符合 ~250 预算）
  - 生产代码：77 行（qs/market/types.py）
  - 测试代码：91 行（tests/unit/market/test_types.py，11 个测试）
- **测试覆盖率:** 100%
- **关键产出:**
  - `Timeframe(Enum)`: DAY="day", WEEK="week"
  - `MarketData` frozen dataclass: symbol, timestamp(tz-aware), timeframe, OHLCV, amount?, adjusted_close?
  - 验证：naive timestamp → TypeError, high<low → ValueError, volume<0 → ValueError
  - 首个 mypy strict 核心域模块
- **关联文件:**
  - 新增：`qs/market/types.py`
  - 新增：`tests/unit/market/test_types.py`
  - 新增：`qs/specs/T2.1.1-spec.md`

---

### T2.2.1 — StoragePath 路径约定工具 + 单测（完成日期 2026-06-02）

- **Task ID:** T2.2.1
- **Epic / Feature:** E2 / F2.2
- **行数:** 142 行（含测试，符合 ~150 预算）
  - 生产代码：~65 行（qs/storage/paths.py）
  - 测试代码：~77 行（tests/unit/storage/test_paths.py，10 个测试）
- **测试覆盖率:** 100%
- **关键产出:**
  - `StoragePath` frozen dataclass: base_dir（默认 ./data）
  - 属性：raw_dir / adjusted_dir / reports_dir
  - 方法：`raw_parquet(symbol, timeframe_value)` / `adjusted_parquet(symbol, timeframe_value)`
  - timeframe_value 为 str 类型（非 Timeframe 枚举），避免 storage→market 依赖
- **关联文件:**
  - 新增：`qs/storage/paths.py`
  - 新增：`tests/unit/storage/test_paths.py`
  - 新增：`qs/specs/T2.2.1-spec.md`

---

### T2.2.2 — ParquetStore（写入/读取 Parquet）+ 单测（完成日期 2026-06-02）

- **Task ID:** T2.2.2
- **Epic / Feature:** E2 / F2.2
- **行数:** 173 行（含测试，符合 ~300 预算）
  - 生产代码：73 行（qs/storage/parquet_store.py）
  - 测试代码：100 行（tests/unit/storage/test_parquet_store.py，9 个测试）
- **测试覆盖率:** 94%（1 未覆盖行为 save(None) ValueError 分支）
- **关键产出:**
  - `ParquetStore` 类：save(df, path) / load(path) / exists(path)
  - pyarrow 引擎，自动创建父目录
  - FileNotFoundError 明确报错、损坏文件异常捕获
  - datetime 列类型保留、空 DataFrame 存取
  - pandas-stubs pyarrow overload 已知问题：`# type: ignore[call-overload]`
- **关联文件:**
  - 新增：`qs/storage/parquet_store.py`
  - 新增：`tests/unit/storage/test_parquet_store.py`
  - 新增：`qs/specs/T2.2.2-spec.md`

---

### T2.2.3 — DataValidator（数据完整性校验）+ 单测（完成日期 2026-06-02）

- **Task ID:** T2.2.3
- **Epic / Feature:** E2 / F2.2
- **行数:** 285 行（含测试，符合 ~250 预算）
  - 生产代码：~150 行（qs/storage/validator.py）
  - 测试代码：~135 行（tests/unit/storage/test_validator.py，20 个测试）
- **测试覆盖率:** 100%
- **关键产出:**
  - `ValidationIssue` frozen dataclass: rule/message/rows
  - `ValidationResult` frozen dataclass: is_valid/issues
  - `DataValidator` 类：5 条规则（缺列/空值/价格一致性/非负/缺日）
  - 缺日检测：间隔 > 3 天报告（简单策略，精确日历待 akshare 引入后升级）
  - 多问题同时返回，不因首个错误中断
- **关联文件:**
  - 新增：`qs/storage/validator.py`
  - 新增：`tests/unit/storage/test_validator.py`
  - 新增：`qs/specs/T2.2.3-spec.md`

---

### T2.3.1 — DataFeed 抽象 + ParquetDataFeed + 单测（完成日期 2026-06-02）

- **Task ID:** T2.3.1
- **Epic / Feature:** E2 / F2.3
- **行数:** 275 行（含测试，符合 ~400 预算）
  - 生产代码：~120 行（qs/market/feed.py）
  - 测试代码：~155 行（tests/unit/market/test_feed.py，11 个测试）
- **测试覆盖率:** 100%
- **关键产出:**
  - `DataFeed` ABC：迭代器接口 `__iter__ → Iterator[MarketData]`
  - `ParquetDataFeed`：从 Parquet 读取，支持前复权（D4）和停牌过滤（D3）
  - 前复权算法：`adjusted_price = raw_price * factor / latest_factor`
  - adjust_factor 列缺失时自动 fallback 到 factor=1.0
  - mypy strict 模式通过
- **关联文件:**
  - 新增：`qs/market/feed.py`
  - 新增：`tests/unit/market/test_feed.py`
  - 新增：`qs/specs/T2.3.1-spec.md`

---

### T2.3.2 — AkshareDataLoader（下载 + 复权因子 + 校验 + 存储）+ 单测（完成日期 2026-06-02）

- **Task ID:** T2.3.2
- **Epic / Feature:** E2 / F2.3
- **行数:** 260 行（含测试，符合 ~350 预算）
  - 生产代码：~100 行（qs/market/loaders/akshare_loader.py）
  - 测试代码：~160 行（tests/unit/market/test_akshare_loader.py，9 个测试）
- **测试覆盖率:** 100%
- **关键产出:**
  - `AkshareDataLoader` 类：download + download_and_store
  - akshare 中文列名 → 英文映射
  - 复权因子 = hfq_close / raw_close
  - 网络错误统一包装为 RuntimeError
  - 下载后 DataValidator 校验，失败抛 ValueError
  - akshare 无 type stubs：`# type: ignore[import-untyped]`
- **关联文件:**
  - 新增：`qs/market/loaders/akshare_loader.py`
  - 新增：`tests/unit/market/test_akshare_loader.py`
  - 新增：`qs/specs/T2.3.2-spec.md`

---

### T3.1.1 — Position + Trade + 单测（完成日期 2026-06-02）

- **Task ID:** T3.1.1
- **Epic / Feature:** E3 / F3.1
- **行数:** 290 行（含测试，符合 ~350 预算）
  - 生产代码：~120 行（qs/portfolio/trade.py + position.py）
  - 测试代码：~170 行（tests/unit/portfolio/test_position.py，17 个测试）
- **测试覆盖率:** 100%
- **关键产出:**
  - `Trade` frozen dataclass：order_id/timestamp/symbol/side/price/quantity/commission/stamp_duty
  - `Position` 可变 dataclass：apply_trade/update_market_price/market_value/unrealized_pnl
  - R1（100 整数倍）和 R6（不允许做空）校验
  - 买入：avg_cost 含佣金加权；卖出：realized_pnl 含费用扣减
- **关联文件:**
  - 新增：`qs/portfolio/trade.py`
  - 新增：`qs/portfolio/position.py`
  - 新增：`tests/unit/portfolio/test_position.py`
  - 新增：`qs/specs/T3.1.1-spec.md`

---

### T3.1.2 — EquitySnapshot + Portfolio（聚合根）+ 单测（完成日期 2026-06-02）

- **Task ID:** T3.1.2
- **Epic / Feature:** E3 / F3.1
- **行数:** 320 行（含测试，符合 ~400 预算）
  - 生产代码：~140 行（qs/portfolio/snapshot.py + portfolio.py）
  - 测试代码：~180 行（tests/unit/portfolio/test_portfolio.py，18 个测试）
- **测试覆盖率:** 100%
- **关键产出:**
  - `EquitySnapshot` frozen dataclass：timestamp/cash/position_value/total_equity/unrealized_pnl/realized_pnl
  - `Portfolio` 聚合根：apply_trade/update_market_price/snapshot/current_equity/total_pnl/drawdown
  - drawdown 维护 peak_equity 追踪
  - Phase 1 单品种，positions dict 设计兼容多品种扩展
- **关联文件:**
  - 新增：`qs/portfolio/snapshot.py`
  - 新增：`qs/portfolio/portfolio.py`
  - 新增：`tests/unit/portfolio/test_portfolio.py`
  - 新增：`qs/specs/T3.1.2-spec.md`

---

### T2.3.1 — MultiDataFeed + PortfolioStrategy + MultiFeedEngine（完成日期 2026-06-03）

- **Task ID:** T2.3.1
- **Epic / Feature:** Phase 2 Sprint 1
- **关键产出:** 多品种数据馈送 + 组合策略基类 + 多品种引擎扩展
- **测试数:** 381

---

### T2.3.2 — 组合风控 + 行业分类（完成日期 2026-06-03）

- **Task ID:** T2.3.2
- **Epic / Feature:** Phase 2 Sprint 2
- **关键产出:** PortfolioRiskManager + SectorClassifier + 行业暴露限制
- **测试数:** 417

---

### T2.3.3 — 相关性分析 + 归因 + 组合评估（完成日期 2026-06-03）

- **Task ID:** T2.3.3
- **Epic / Feature:** Phase 2 Sprint 3
- **关键产出:** 相关性矩阵 + 收益归因 + 组合级绩效评估
- **测试数:** 465

---

### T2.4.1 — 组合报告 + CLI + E2E（完成日期 2026-06-03）

- **Task ID:** T2.4.1
- **Epic / Feature:** Phase 2 Sprint 4
- **关键产出:** PortfolioReporter + CLI run-portfolio 命令 + E2E 测试
- **测试数:** 497

---

### T2.4.2 — 用户手册 + 设计说明 + 集成测试（完成日期 2026-06-04）

- **Task ID:** T2.4.2
- **Epic / Feature:** Phase 2 Sprint 6
- **关键产出:** 用户手册 + 设计说明更新 + 集成测试完善
- **测试数:** 531

---

### T3.2.1 ~ T3.3.1 — 统一回测/实盘架构（完成日期 2026-06-04）

- **Epic / Feature:** Phase 3 (7 Sprint)
- **关键产出:** Environment 抽象 + MockBroker + WalkForwardValidator + 实盘风控
- **测试数:** 693

---

### T4.1.1 ~ T4.4.1 — 因子引擎 + ML 选股（完成日期 2026-06-04）

- **Epic / Feature:** Phase 4 (4 Sprint)
- **关键产出:** 14 个因子 + FactorEngine + IC/分层/相关性分析 + LightGBM/XGBoost + MLflow 追踪
- **测试数:** 824

---

### T5.1.1 ~ T5.2.1 — 多股数据管道 + 截面 ML（完成日期 2026-06-04）

- **Epic / Feature:** Phase 5
- **关键产出:** UniverseManager + FactorPipeline + CrossSectionalEngine + Walk-forward 模式
- **测试数:** 860

---

### T6.1.1 ~ T6.2.1 — Web 可视化 + 统一导航（完成日期 2026-06-04）

- **Epic / Feature:** Phase 6
- **关键产出:** FastAPI Web 界面 + 因子/ML 页面 + 统一导航 + 数据管理页面
- **测试数:** 906

---

**最后更新：** 2026-06-04（Phase 6 完成）

---

### T10.1 — 右侧趋势跟随交易系统改造（完成日期 2026-11-30）

- **Epic / Feature:** Phase 10（业务化改造）
- **关键产出:**
  - `TrendAnalyzer` 共用规则：建仓 / 加仓 / 减仓 / 清仓 + ATR 风险仓位
  - `TrendPortfolioBacktester`：收盘决策、次日开盘成交、组合约束、基准对比
  - `qs trend-backtest` CLI + `qs signal daily` 重写（12 只标的、0.5% 风险）
  - Web `/signal` 页面改为 12 只标的每日动作表（含止损与理由）
- **回测结果:** 2022-02~2026-11 收益 +68.7%、回撤 -11.8%；等权 +62.9%/-48.6%；
  510300 -1.1%/-28.8%；参数敏感性全部为正
- **测试数:** 1020

---

**最后更新：** 2026-11-30（T10 完成）

---

### T10.2 — 趋势交易页面细化：独立菜单 + 中文名 + 详情页（完成日期 2026-11-30）

- **Epic / Feature:** Phase 10（业务化改造）
- **关键产出:**
  - 导航「信号」更名「趋势交易」，首页功能卡片同步
  - `qs/market/names.py`：股票 + ETF 中文名，7 天本地缓存，网络失败用内置兜底
  - 信号表、CLI、持仓列表统一显示「中文名（代码）」
  - 详情页 `/signal/detail/{symbol}`：当前建议、120 日 SVG K 线 + MA20/MA60 + 成交量、
    量价分析（量比/5 日 20 日量能/涨跌日量能/OBV/突破形态）、13 个常用因子、
    7 条建仓或 5 条持仓规则逐项检查
  - 信号表「理由」右侧增加「详情 →」链接
- **Spec:** `qs/specs/T10.2-signal-detail-spec.md`
- **测试:** 新增 names 缓存 7 例、详情分析 6 例、页面/K线/路由 7 例；全套 1040 通过
- **自检:** ruff / ruff format / mypy（157 文件）全绿
- **关联文件:** `qs/market/names.py`、`qs/signal/detail.py`、`qs/web/kline.py`、
  `qs/web/signal_pages.py`、`qs/web/nav.py`、`qs/web/app.py`、`qs/signal/service.py`、
  `qs/execution/cli/signal_cmd.py`

---

**最后更新：** 2026-11-30（T10.2 完成）
