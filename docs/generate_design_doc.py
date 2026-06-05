"""生成详细设计说明书 Word 文档。  # noqa: E501

运行: uv run python docs/generate_design_doc.py
"""

from __future__ import annotations

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Pt, RGBColor

doc = Document()

# 样式设置
style = doc.styles["Normal"]
style.font.name = "微软雅黑"
style.font.size = Pt(11)
style.paragraph_format.space_after = Pt(6)

for level in range(1, 4):
    h = doc.styles[f"Heading {level}"]
    h.font.name = "微软雅黑"
    h.font.color.rgb = RGBColor(0x1A, 0x56, 0xDB)


def add_h1(text: str) -> None:
    doc.add_heading(text, level=1)


def add_h2(text: str) -> None:
    doc.add_heading(text, level=2)


def add_h3(text: str) -> None:
    doc.add_heading(text, level=3)


def add_para(text: str, bold: bool = False) -> None:
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold = bold
    return p


def add_bullet(text: str) -> None:
    doc.add_paragraph(text, style="List Bullet")


def add_table(headers: list[str], rows: list[list[str]]) -> None:
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Light Grid Accent 1"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = h
        for p in cell.paragraphs:
            for run in p.runs:
                run.bold = True
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            table.rows[ri + 1].cells[ci].text = val


# ========================================================================
# 正文开始
# ========================================================================

doc.add_heading("qs 详细设计说明书", level=0)
doc.add_paragraph("版本：v2.0").runs[0].font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
doc.add_paragraph("更新日期：2026-06-05").runs[0].font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
doc.add_page_break()

# ---- 1. 引言 ----
add_h1("1. 引言")

add_h2("1.1 编写目的")
add_para(
    "本文档描述 qs（A 股量化交易系统）的详细设计方案，覆盖 15 个模块的内部结构、"
    "关键算法、数据设计和接口规范。面向开发者和 AI 协作编程。"
)

add_h2("1.2 项目背景")
add_para(
    "qs 是个人 A 股量化交易系统，支持数据管理、因子分析、ML 选股、轮动回测和 Web 可视化界面。"
    "已完成 Phase 1~6，共 29 个 Sprint，906 个测试全绿。"
)

add_h2("1.3 参考资料")
add_bullet("docs/architecture.md — 架构设计文档")
add_bullet("docs/prd.md — 产品需求文档")
add_bullet("docs/roadmap.md — 开发路线图")
add_bullet("docs/glossary.md — 术语与知识库")

# ---- 2. 总体设计 ----
doc.add_page_break()
add_h1("2. 总体设计")

add_h2("2.1 系统架构")
add_para("三层架构（受六边形架构启发）：")
add_bullet("应用层：CLI + Web 界面（FastAPI）")
add_bullet("领域层：回测引擎 + 策略 + 因子 + ML 训练（纯净，不依赖外部库）")
add_bullet("基础设施层：akshare/BaoStock 数据加载 + Parquet 存储 + 报告生成")

add_h2("2.2 目录结构")
add_table(
    ["模块", "路径", "职责"],
    [
        ["backtest", "qs/backtest/", "单股引擎 + 截面轮动引擎 + Walk-forward"],
        ["broker", "qs/broker/", "撮合器 + 滑点 + 手续费 + PaperBroker + LiveBroker"],
        ["commons", "qs/commons/", "时钟、日志、配置、类型定义"],
        ["execution", "qs/execution/", "CLI + BacktestRunner + 优化器 + TradingEngine"],
        ["factor", "qs/factor/", "因子计算引擎 + IC/IR 分析 + 截面分析 + 存储"],
        ["market", "qs/market/", "行情数据 + akshare/BaoStock 下载 + 批量加载 + 股票池"],
        ["ml", "qs/ml/", "ML 训练器（LightGBM/XGBoost）+ 截面训练 + 实验追踪"],
        ["portfolio", "qs/portfolio/", "持仓 + 账户 + Trade + 权重分配 + 业绩归因"],
        ["reporting", "qs/reporting/", "CSV + QuantStats HTML 报告"],
        ["risk", "qs/risk/", "风控规则（基础/组合/实盘/熔断/资金限制）"],
        ["simulation", "qs/simulation/", "模拟盘引擎"],
        ["storage", "qs/storage/", "Parquet 存储 + 路径约定 + 数据校验"],
        ["strategy", "qs/strategy/", "策略基类 + 指标（EMA/SMA/RSI/布林带）+ 内置策略"],
        ["web", "qs/web/", "FastAPI Web 界面（9 个路由模块）"],
    ],
)

add_h2("2.3 技术栈")
add_table(
    ["类别", "技术"],
    [
        ["语言", "Python 3.11~3.14"],
        ["包管理", "uv + pyproject.toml"],
        ["数据源", "akshare（主）+ BaoStock（备用）"],
        ["存储", "Parquet（pyarrow）"],
        ["回测引擎", "自研事件驱动 + 截面轮动"],
        ["因子", "14 个 A 股因子（动量/波动/量价/技术指标）"],
        ["ML", "LightGBM + XGBoost + scikit-learn"],
        ["实验管理", "MLflow"],
        ["Web", "FastAPI + uvicorn"],
        ["报告", "QuantStats（HTML）+ CSV"],
        ["CLI", "Click"],
        ["代码质量", "ruff + mypy (strict) + pre-commit + import-linter"],
    ],
)

# ---- 3. 模块设计说明 ----
doc.add_page_break()
add_h1("3. 模块设计说明")

# -- commons --
add_h2("3.1 commons 模块（基础设施）")
add_para("提供全局共享的基础设施：时钟、日志、配置、类型。")

add_h3("3.1.1 commons/types.py — 类型定义")
add_table(
    ["类型", "用途"],
    [
        ["Symbol", "标的代码（str 子类）"],
        ["Money", "金额（float 的 TypeAlias）"],
        ["Percentage", "百分比（float 的 TypeAlias）"],
        ["Timeframe", "时间框架枚举（DAY/WEEK）"],
    ],
)

add_h3("3.1.2 commons/clock.py — 时钟抽象")
add_para(
    "Clock 抽象基类 + SystemClock（实盘）+ SimulatedClock（回测）。回测引擎通过 SimulatedClock 控制时间推进。"
)

add_h3("3.1.3 commons/logging.py — 日志工厂")
add_para("get_logger() 封装 loguru，统一日志格式和输出目标。")

# -- storage --
add_h2("3.2 storage 模块（存储层）")

add_h3("3.2.1 StoragePath — 路径约定")
add_para(
    "统一管理所有数据文件的路径。raw_dir 存原始行情数据，factors_dir 存因子数据，"
    "report_dir 存报告。文件命名约定：{symbol}_{timeframe}.parquet 和 {symbol}_{timeframe}_factors.parquet。"
)

add_h3("3.2.2 ParquetStore — Parquet 读写")
add_para("基于 pyarrow 的 Parquet 文件读写。save() 写入 DataFrame，load() 读取并返回 DataFrame。")

add_h3("3.2.3 DataValidator — 数据校验")
add_para("校验下载的行情数据完整性：空值检测、价格异常（high < low）、缺失日期检测。")

# -- market --
add_h2("3.3 market 模块（行情数据）")

add_h3("3.3.1 MarketData 数据结构")
add_table(
    ["字段", "类型", "说明"],
    [
        ["symbol", "str", "标的代码"],
        ["date", "datetime", "交易日期"],
        ["open/high/low/close", "float", "OHLC 价格"],
        ["volume", "int", "成交量（股）"],
        ["amount", "float", "成交额（元）"],
        ["adjust_factor", "float", "前复权因子"],
    ],
)

add_h3("3.3.2 数据加载器")
add_para(
    "AkshareDataLoader（主数据源）+ BaoStockDataLoader（备用）。两者都实现了 download_and_store() 方法，下载日线数据并自动存储。"
)

add_h3("3.3.3 DataFeed 抽象")
add_para(
    "ParquetDataFeed 实现迭代器接口，逐 Bar 吐出行情数据。支持前复权计算和停牌过滤（volume == 0 跳过）。"
    "MultiDataFeed 支持多标的同时迭代，按时间戳对齐。"
)

add_h3("3.3.4 批量加载与股票池")
add_para(
    "BatchDataLoader 支持批量下载（带限速和重试）。Universe 管理股票池"
    "（HS300/ZZ500），symbols() 返回成分股列表。"
)

# -- factor --
add_h2("3.4 factor 模块（因子计算与分析）")

add_h3("3.4.1 因子引擎")
add_para(
    "FactorEngine 接收 DataFrame，按顺序计算所有注册因子（14 个），返回追加因子列的 DataFrame。"
)
add_para("14 个内置因子分 5 类：")
add_table(
    ["类别", "因子", "计算逻辑"],
    [
        ["动量", "momentum_20d/60d/120d", "N 日涨跌幅"],
        ["动量", "reversal_5d", "5 日负收益（短期反转）"],
        ["波动", "hist_volatility_20d", "20 日收益率标准差"],
        ["波动", "atr_ratio_14d", "14 日 ATR / 收盘价"],
        ["量价", "volume_ratio_20d", "20 日均量 / 60 日均量"],
        ["量价", "turnover_proxy_20d", "成交额 / 总市值代理"],
        ["量价", "volume_price_div_20d", "量价相关性偏离"],
        ["技术", "rsi_14d", "14 日 RSI（0~100）"],
        ["技术", "boll_pos_20d", "布林带位置（0~1）"],
        ["技术", "roc_12d", "12 日变化率"],
        ["基本面代理", "liquidity_20d", "20 日成交额均值"],
        ["基本面代理", "price_level", "当前价 / N 日最高价"],
    ],
)

add_h3("3.4.2 IC 分析器")
add_para(
    "ICAnalyzer 计算因子与前瞻收益的时序相关性。输出指标：IC 均值（预测力）、"
    "IR（IC 均值 / IC 标准差，稳定性）、胜率（IC > 0 的比例）、评级（A/B/C/D）。"
)

add_h3("3.4.3 截面分析")
add_para(
    "CrossSectionalAnalyzer 在多股面板数据上做截面 IC 分析。"
    "FactorPipeline 负责加载多股因子面板（Panel DataFrame），供 ML 训练使用。"
)

add_h3("3.4.4 因子存储")
add_para("FactorStore 负责因子的 Parquet 持久化，save() 和 load() 接口与 ParquetStore 类似。")

# -- strategy --
add_h2("3.5 strategy 模块（策略）")

add_h3("3.5.1 Strategy 基类")
add_table(
    ["方法", "用途"],
    [
        ["on_start(ctx)", "回测开始时调用，可做初始化"],
        ["on_bar(ctx)", "每根 K 线触发，策略核心逻辑"],
        ["on_finish(ctx)", "回测结束时调用"],
        ["buy(symbol, quantity, reason)", "产生买入信号"],
        ["sell(symbol, quantity, reason)", "产生卖出信号"],
        ["drain_signals()", "取出并清空信号队列"],
    ],
)

add_h3("3.5.2 PortfolioStrategy")
add_para("多标的策略基类。接收 symbol_list，在 on_bar 中可以管理多只股票的持仓。")

add_h3("3.5.3 内置策略")
add_table(
    ["策略", "逻辑"],
    [
        ["MACrossStrategy", "双均线交叉（快线上穿慢线买入，下穿越卖出）"],
        ["TrendBreakoutStrategy", "趋势突破（突破 N 日高点买入，跌破 M 日低点卖出）"],
        ["BollingerRevertStrategy", "布林带均值回归（触及下轨买入，触及上轨卖出）"],
        ["MomentumStrategy", "动量策略（N 日涨幅最高的标的买入）"],
        ["CombinedStrategy", "双策略组合（趋势突破 + 布林回归）"],
        ["MLScoringStrategy", "ML 评分策略（用模型预测分数决定买卖）"],
        ["MLTopNStrategy", "ML Top-N 轮动策略（定期选 Top-N 调仓）"],
    ],
)

add_h3("3.5.4 指标库")
add_para(
    "增量式指标计算（每来一根 K 线更新一次）：SMA、EMA、RSI、布林带、ATR、ROC、"
    "VolumeMA、HighLowChannel。所有指标继承 Indicator 基类，支持 warm-up 期检测。"
)

# -- broker --
add_h2("3.6 broker 模块（撮合器）")

add_h3("3.6.1 SimulatedBroker")
add_para(
    "用收盘价撮合。处理流程：接收 Signal → 应用滑点（SlippageModel）→ 计算手续费（FeeModel）→ 产出 Trade。"
)

add_h3("3.6.2 手续费模型")
add_table(
    ["费用", "规则"],
    [
        ["佣金", "万分之三（双向），单笔最低 5 元"],
        ["印花税", "千分之一（仅卖出）"],
    ],
)

add_h3("3.6.3 PaperBroker / LiveBroker")
add_para(
    "PaperBroker 用于模拟盘（信号记录不实际撮合）。LiveBroker 用于实盘"
    "（通过 akshare 获取实时价格，记录订单状态）。"
)

# -- portfolio --
add_h2("3.7 portfolio 模块（账户总账）")

add_h3("3.7.1 核心数据结构")
add_table(
    ["类", "职责"],
    [
        ["Position", "单标的持仓（成本价、数量、已实现盈亏）"],
        ["Portfolio", "聚合根（现金 + 所有持仓 + apply_trade + 快照）"],
        ["Trade", "交易记录（买卖方向、价格、数量、手续费）"],
        ["EquitySnapshot", "权益快照（总权益、现金、持仓市值）"],
        ["PortfolioView", "只读视图（给策略查看，不能修改）"],
    ],
)

add_h3("3.7.2 权重分配")
add_para("等权分配（equal_weight）+ 风险平价（risk_parity，Spinu 2013 算法）。")

add_h3("3.7.3 业绩归因")
add_para("按标的和按时间的收益归因，区分持仓收益和交易收益。")

# -- risk --
add_h2("3.8 risk 模块（风控）")

add_h3("3.8.1 风控规则体系")
add_table(
    ["规则", "阈值", "效果"],
    [
        ["仓位上限", "单标的 ≤ 总权益 30%", "拒绝超限买入"],
        ["单日止损", "单日亏损 ≤ -5%", "触发后卖出全部持仓"],
        ["最大回撤", "总回撤 ≤ -20%", "触发后停止交易"],
        ["卖出校验", "必须有持仓才能卖", "拒绝非法卖出"],
        ["手数校验", "卖出数量 ≤ 持仓数量", "防止超卖"],
    ],
)

add_h3("3.8.2 实盘风控")
add_para(
    "LiveRiskManager 额外包含：CapitalLimitRule（资金限制）+ CircuitBreaker（熔断机制，连续亏损暂停交易）。"
)

# -- backtest --
add_h2("3.9 backtest 模块（回测引擎）")

add_h3("3.9.1 单股引擎")
add_para(
    "BacktestEngine 主循环：on_start → for bar in feed: step(bar) → on_finish。"
    "每根 K 线：feed 推送 bar → 策略 on_bar → 撮合器执行信号 → 风控检查 → 快照。"
)

add_h3("3.9.2 截面轮动引擎")
add_para(
    "CrossSectionalEngine 在多股面板上做轮动回测。每个再平衡日："
    "加载因子面板 → ML 模型打分 → 选 Top-N → 调仓。"
    "支持 Walk-forward 模式（每个调仓日只用当时已有的数据重新训练，消除前视偏差）。"
)

add_h3("3.9.3 Walk-forward")
add_para(
    "WalkForwardRunner 将数据分为多个训练窗口。每个窗口："
    "前 train_window 天做训练，之后 rebalance_days 天做回测。"
    "滑动窗口直到覆盖全部数据。"
)

# -- ml --
add_h2("3.10 ml 模块（机器学习）")

add_h3("3.10.1 训练器")
add_para(
    "MLTrainer 支持单股训练（LightGBM/XGBoost）。输入 DataFrame，"
    "自动切分训练/验证/测试集，输出训练结果（R²、特征重要性）。"
)

add_h3("3.10.2 截面训练器")
add_para(
    "CrossSectionalTrainer 在多股面板数据上训练。面板格式：每行 = (日期, 标的) × (因子列 + 前瞻收益)。"
    "训练后可用 score() 对全量数据打分，输出 Top-N 选股推荐。"
)

add_h3("3.10.3 数据集构建")
add_para("DatasetBuilder 负责特征工程：切分训练/验证/测试集（按时间顺序，不随机）。")

add_h3("3.10.4 实验追踪")
add_para("MLflow 集成，自动记录每次训练的参数、指标和模型文件。")

# -- web --
add_h2("3.11 web 模块（Web 界面）")

add_h3("3.11.1 架构")
add_para(
    "FastAPI 应用，路由拆分为 9 个模块。每个模块一个文件，负责一组相关页面。"
    "所有页面共用 nav.py 中的导航栏和 CSS 样式。"
)

add_h3("3.11.2 路由模块")
add_table(
    ["文件", "路由", "功能"],
    [
        ["app.py", "/, /api/backtest, /api/symbols", "应用入口 + 首页回测"],
        ["backtest_pages.py", "/backtest", "单股回测结果页"],
        ["compare_pages.py", "/compare", "多策略对比页"],
        ["factor_pages.py", "/factor, /factor/detail", "因子分析 + 单因子详情"],
        ["ml_pages.py", "/ml, /ml/train-form, /ml/score", "ML 训练 + 评分"],
        ["rotation_pages.py", "/rotation", "截面训练 + 轮动回测"],
        ["data_pages.py", "/data, /data/download, /data/batch, /data/compute-factors", "数据管理"],
        ["live_pages.py", "/live, /simulation, /ws/signals", "实时行情 + 模拟盘"],
        ["dashboard.py", "/api/status, /api/positions", "实时仪表盘 API"],
    ],
)

add_h3("3.11.3 共享组件（nav.py）")
add_para(
    "_build_nav() 生成统一导航栏（SVG logo + 7 个导航项 + 高亮当前页）。"
    "_SHARED_CSS 提供 Slate 色系的专业金融风格样式（白底 + 蓝色调 + 卡片 + 表格外边框 + 分页）。"
    "_build_search_select() 生成可搜索下拉框（支持模糊搜索标的代码）。"
)

add_h3("3.11.4 数据管理页面")
add_para(
    "data_pages.py 提供完整的数据操作：下载单股数据、批量下载（后台线程 + 进度轮询）、"
    "因子计算。表格显示股票中文名称和板块信息（通过 akshare 缓存，6 小时 TTL）。"
)

# -- execution --
add_h2("3.12 execution 模块（应用层）")

add_h3("3.12.1 BacktestRunner")
add_para("Builder 模式，链式调用配置回测参数：.strategy() .cash() .run(feed)。")

add_h3("3.12.2 BacktestEvaluator")
add_para("评估回测结果，输出总收益、年化收益、最大回撤、夏普比率、胜率、评级（A/B/C/D）。")

add_h3("3.12.3 CLI")
add_para(
    "Click 命令行工具。子命令：download、run-backtest、factor compute/analyze、"
    "ml train/train-cross、batch-download。"
)

add_h3("3.12.4 TradingEngine")
add_para(
    "实盘/模拟盘交易引擎。Environment 抽象（BACKTEST/PAPER/LIVE），同一套策略代码切换环境即可。"
)

# -- reporting --
add_h2("3.13 reporting 模块（报告）")

add_h3("3.13.1 报告器")
add_table(
    ["报告器", "输出格式", "用途"],
    [
        ["CSVReporter", "trades.csv, equity.csv", "交易明细和权益曲线"],
        ["QuantStatsReporter", "HTML", "QuantStats 生成的专业分析报告"],
        ["PortfolioReporter", "HTML", "组合回测的量化报告"],
        ["ChineseReporter", "HTML", "中文版量化报告"],
    ],
)

# -- simulation --
add_h2("3.14 simulation 模块（模拟盘）")

add_h3("3.14.1 PaperEngine")
add_para(
    "模拟盘引擎。scan_all() 在全市场扫描信号（加载所有标的的行情，运行策略，收集买入/卖出信号）。"
    "信号包含：标的、策略、方向、数量、价格、原因、时间戳。"
)

# ---- 4. 数据设计 ----
doc.add_page_break()
add_h1("4. 数据设计")

add_h2("4.1 存储路径")
add_table(
    ["数据类型", "路径模式", "示例"],
    [
        ["行情数据", "data/raw/{symbol}_{tf}.parquet", "data/raw/600519_day.parquet"],
        [
            "因子数据",
            "data/factors/{symbol}_{tf}_factors.parquet",
            "data/factors/600519_day_factors.parquet",
        ],
        ["ML 模型", "data/factors/{symbol}_{model}.joblib", "data/factors/600519_lightgbm.joblib"],
        ["回测报告", "data/reports/", "data/reports/"],
    ],
)

add_h2("4.2 Parquet 文件结构")
add_para("行情数据列：date, open, high, low, close, volume, amount, adjust_factor")
add_para(
    "因子数据列：date, open, high, low, close, volume, amount, adjust_factor, "
    "momentum_20d, momentum_60d, ..., rsi_14d, boll_pos_20d, ..."
)

add_h2("4.3 股票名称缓存")
add_para(
    "Web 页面通过 akshare 的 stock_info_a_code_name() 获取全 A 股代码-名称映射，"
    "缓存在内存中（TTL = 6 小时），避免频繁请求。"
)

# ---- 5. 接口设计 ----
doc.add_page_break()
add_h1("5. 接口设计")

add_h2("5.1 Web API 接口")
add_table(
    ["方法", "路径", "功能"],
    [
        ["GET", "/api/symbols", "获取可用标的列表"],
        ["GET", "/api/backtest", "运行回测（参数：symbol, start, end, strategy）"],
        ["GET", "/api/live", "获取实时行情（参数：symbol）"],
        ["GET", "/api/scan", "全市场信号扫描（参数：strategy, start, end）"],
        ["GET", "/api/factor/analysis", "因子分析（参数：symbol）"],
        ["GET", "/api/ml/models", "已保存模型列表"],
        ["GET", "/api/status", "系统状态"],
        ["GET", "/api/data/batch/progress", "批量下载进度（参数：task_id）"],
    ],
)

add_h2("5.2 CLI 接口")
add_table(
    ["命令", "用途"],
    [
        ["qs download --symbol X --start Y --end Z", "下载单股数据"],
        ["qs batch-download --universe hs300", "批量下载股票池"],
        ["qs run-backtest --symbol X --strategy Y", "运行回测"],
        ["qs factor compute --symbol X", "计算因子"],
        ["qs factor analyze --symbol X", "因子分析"],
        ["qs ml train --symbol X --model lightgbm", "训练 ML 模型"],
        ["qs ml train-cross --universe hs300", "截面 ML 训练"],
    ],
)

add_h2("5.3 模块依赖规则")
add_para("15×15 依赖矩阵，由 import-linter 强制执行。核心规则：")
add_bullet("所有模块可依赖 commons（基础设施）")
add_bullet("web 可依赖所有模块（最外层）")
add_bullet("commons 不依赖任何业务模块（最内层）")
add_bullet("strategy 不依赖 broker（策略不知道撮合细节）")
add_bullet("domain（portfolio/strategy/risk）不依赖 infrastructure（market/storage）")

# ---- 6. 测试方案 ----
doc.add_page_break()
add_h1("6. 测试方案")

add_h2("6.1 测试规模")
add_para("906 个测试，覆盖率 > 80%。分布在 tests/unit/ 和 tests/integration/ 下。")

add_h2("6.2 测试策略")
add_bullet("单元测试：每个模块独立测试，mock 外部依赖（网络、文件系统）")
add_bullet("集成测试：端到端回测流程、风控触发场景、Walk-forward 验证")
add_bullet("Web 测试：FastAPI TestClient 测试路由和 HTML 输出")
add_bullet("import-linter：验证模块依赖矩阵不被违反")

add_h2("6.3 质量门禁")
add_table(
    ["检查项", "工具", "要求"],
    [
        ["代码风格", "ruff", "0 错误"],
        ["类型检查", "mypy --strict", "0 错误（baostock stubs 除外）"],
        ["依赖规则", "import-linter", "全部合约通过"],
        ["测试", "pytest", "全部通过"],
        ["覆盖率", "pytest-cov", "≥ 75%"],
    ],
)

# ---- 7. 限制与待扩展项 ----
doc.add_page_break()
add_h1("7. 限制与待扩展项")

add_h2("7.1 当前限制")
add_bullet("仅支持 A 股日/周线数据（不支持日内/Tick）")
add_bullet("不接真实券商账户（Mock 接口设计）")
add_bullet("不做高频交易、加密货币、美股、外汇")
add_bullet("Web 界面不含用户系统（单用户场景）")
add_bullet("不做任务队列（长任务同步执行）")

add_h2("7.2 待扩展项")
add_bullet("数据管理：去重检测、逐行删除、垃圾数据清理")
add_bullet("Web 界面：回测参数可调（快慢线天数等）")
add_bullet("实时推送：WebSocket 信号推送的客户端重连优化")
add_bullet("报告导出：Web 端下载 QuantStats HTML 报告")

# ---- 附录 ----
doc.add_page_break()
add_h1("附录 A：项目规模统计")

add_table(
    ["维度", "数值"],
    [
        ["生产代码", "15,684 行（118 文件）"],
        ["测试代码", "14,321 行（108 文件）"],
        ["测试数量", "906"],
        ["模块数", "15 个"],
        ["Sprint 数", "29 个"],
        ["依赖包", "20+ 个"],
    ],
)

# ---- 保存 ----
doc.save("docs/qs_详细设计说明书_v2.docx")
print("已生成: docs/qs_详细设计说明书_v2.docx")
