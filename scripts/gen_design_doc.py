"""生成详细设计说明书 Word 文档（参照 GB8567 标准）。"""

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


def _shading(cell, color: str) -> None:
    tc = cell._element.get_or_add_tcPr()
    el = tc.makeelement(qn("w:shd"), {qn("w:fill"): color, qn("w:val"): "clear"})
    tc.append(el)


def _table(doc, headers, rows):
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]
        c.text = h
        for p in c.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(10)
        _shading(c, "E8F0FE")
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            c = t.rows[ri + 1].cells[ci]
            c.text = str(val)
            for p in c.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(10)
    return t


def _code(doc, text):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.name = "Courier New"
    run.font.size = Pt(9)


def build_design_doc():
    doc = Document()
    for s in doc.sections:
        s.top_margin = Cm(2.5)
        s.bottom_margin = Cm(2.5)
        s.left_margin = Cm(2.8)
        s.right_margin = Cm(2.8)

    # ====== 封面 ======
    for _ in range(6):
        doc.add_paragraph()
    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t.add_run("qs 量化回测系统")
    r.font.size = Pt(28)
    r.bold = True
    r.font.color.rgb = RGBColor(0x1A, 0x73, 0xE8)
    st = doc.add_paragraph()
    st.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = st.add_run("详细设计说明书")
    r.font.size = Pt(20)
    r.font.color.rgb = RGBColor(0x5F, 0x63, 0x68)
    doc.add_paragraph()
    doc.add_paragraph()
    info = doc.add_paragraph()
    info.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = info.add_run("版本 2.0\n2026 年 6 月")
    r.font.size = Pt(12)
    r.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)
    doc.add_page_break()

    # ====== 1. 引言 ======
    doc.add_heading("1. 引言", level=1)

    doc.add_heading("1.1 编写目的", level=2)
    doc.add_paragraph(
        "本文档详细描述 qs 量化回测系统的设计细节，包括系统架构、模块设计、"
        "数据结构、算法实现、接口规范和测试方案。"
        "本文档面向开发人员、技术评审人员和后续维护人员。"
    )

    doc.add_heading("1.2 项目背景", level=2)
    _table(
        doc,
        ["项目", "内容"],
        [
            ["系统名称", "qs 量化回测系统"],
            ["版本", "2.0（Phase 2 多品种组合投资）"],
            ["开发语言", "Python 3.12+"],
            ["目标市场", "A 股"],
            ["数据源", "BaoStock"],
        ],
    )

    doc.add_heading("1.3 参考资料", level=2)
    refs = [
        "GB/T 8567-2006《计算机软件文档编制规范》",
        "qs 产品需求说明书（PRD）",
        "qs 架构设计文档（architecture.md）",
        "qs 领域模型文档（domain_model.md）",
    ]
    for ref in refs:
        doc.add_paragraph(ref, style="List Bullet")

    doc.add_page_break()

    # ====== 2. 总体设计 ======
    doc.add_heading("2. 总体设计", level=1)

    doc.add_heading("2.1 系统架构", level=2)
    doc.add_paragraph("系统采用三层架构，受六边形架构启发：")
    doc.add_paragraph("应用层（execution）：CLI / API 入口，负责组件装配和流程编排。")
    doc.add_paragraph(
        "领域层（domain core）：MarketData、Strategy、Portfolio、RiskManager、Broker、BacktestEngine 等核心业务对象。领域层不依赖任何外部框架。"
    )
    doc.add_paragraph(
        "基础设施层（infrastructure）：BaoStockDataLoader、ParquetStore、SimulatedBroker 等外部适配器。"
    )

    doc.add_heading("2.2 技术架构", level=2)
    _table(
        doc,
        ["层级", "技术选型", "说明"],
        [
            ["数据源", "BaoStock", "A 股日/周线 K 线数据"],
            ["存储", "Parquet (pyarrow)", "列式存储，高压缩比"],
            ["计算", "纯 Python", "无 numpy/scipy 依赖（领域层）"],
            ["图表", "Matplotlib", "报告内嵌图表（base64 PNG）"],
            ["CLI", "Click", "命令行框架"],
            ["日志", "loguru", "结构化日志"],
            ["测试", "pytest", "单元 + 集成 + E2E"],
            ["类型检查", "mypy (strict)", "核心域严格模式"],
            ["Lint", "ruff", "格式化 + 代码规范"],
            ["依赖检查", "import-linter", "模块间依赖规则校验"],
            ["包管理", "uv + pyproject.toml", "现代 Python 打包"],
        ],
    )

    doc.add_heading("2.3 功能架构", level=2)
    doc.add_paragraph("系统由 10 个一级模块组成，按功能划分为 4 个域：")
    _table(
        doc,
        ["功能域", "模块", "职责"],
        [
            ["基础设施", "commons", "时钟、日志、类型定义"],
            ["基础设施", "storage", "Parquet 文件读写、数据校验"],
            ["基础设施", "market", "行情数据下载、加载、多品种合并"],
            ["核心业务", "strategy", "策略基类、技术指标、5 种内置策略"],
            ["核心业务", "broker", "模拟撮合、滑点、佣金"],
            ["核心业务", "risk", "8 条风控规则（单品种 + 组合级）"],
            ["核心业务", "portfolio", "账户总账、持仓、权益曲线、归因分析"],
            ["核心业务", "backtest", "回测引擎（事件循环驱动）"],
            ["应用层", "execution", "Runner、优化器、CLI"],
            ["应用层", "reporting", "HTML 报告生成"],
        ],
    )

    doc.add_heading("2.4 功能列表", level=2)
    _table(
        doc,
        ["编号", "功能", "说明"],
        [
            ["F01", "数据下载", "从 BaoStock 下载 A 股日线/周线数据"],
            ["F02", "单品种回测", "单只股票的策略回测"],
            ["F03", "批量回测", "多只股票同时回测并排名"],
            ["F04", "Walk-Forward 验证", "滚动窗口验证策略泛化能力"],
            ["F05", "多品种组合回测", "共享资金池的组合回测"],
            ["F06", "组合风控", "总仓位/单品种权重/行业集中度三重限制"],
            ["F07", "组合分析", "相关性矩阵、业绩归因、行业分析"],
            ["F08", "组合优化", "等权/反波动率/风险平价权重分配"],
            ["F09", "报告生成", "HTML 报告（单品种 + 组合）"],
        ],
    )

    doc.add_page_break()

    # ====== 3. 模块设计说明 ======
    doc.add_heading("3. 模块设计说明", level=1)

    # --- 3.1 Market ---
    doc.add_heading("3.1 market 模块（行情数据）", level=2)
    doc.add_paragraph("功能：K 线数据表达、下载、加载、多品种合并。")
    doc.add_paragraph(
        "关键类：MarketData（不可变 K 线）、Timeframe 枚举、DataFeed（迭代器接口）、ParquetDataFeed、MultiDataFeed、SectorClassifier。"
    )
    doc.add_heading("3.1.1 MarketData 数据结构", level=3)
    _table(
        doc,
        ["字段", "类型", "说明"],
        [
            ["symbol", "Symbol", "标的代码"],
            ["timestamp", "datetime", "K 线时间（含时区）"],
            ["timeframe", "Timeframe", "时间框架（DAY / WEEK）"],
            ["open", "float", "开盘价"],
            ["high", "float", "最高价"],
            ["low", "float", "最低价"],
            ["close", "float", "收盘价"],
            ["volume", "float", "成交量"],
            ["amount", "float?", "成交额（可选）"],
            ["adjusted_close", "float?", "复权收盘价（可选）"],
        ],
    )
    doc.add_heading("3.1.2 MultiDataFeed 算法", level=3)
    doc.add_paragraph(
        "MultiDataFeed 接收 N 个 DataFeed，按日期排序交替 yield bar。"
        "同一交易日内，先 yield 第一个品种的 bar，再 yield 第二个品种的 bar，以此类推。"
        "引擎通过 bar.symbol 区分品种，路由到对应的子策略。"
    )

    # --- 3.2 Portfolio ---
    doc.add_heading("3.2 portfolio 模块（账户总账）", level=2)
    doc.add_paragraph(
        "功能：现金管理、多品种持仓、权益快照、交易记录、相关性分析、业绩归因、行业分析、权重分配。"
    )

    doc.add_heading("3.2.1 Portfolio 数据结构", level=3)
    _table(
        doc,
        ["字段", "类型", "说明"],
        [
            ["initial_cash", "float", "初始资金"],
            ["cash", "float", "当前现金"],
            ["positions", "dict[Symbol, Position]", "各品种持仓"],
            ["equity_curve", "list[EquitySnapshot]", "权益曲线"],
            ["trades", "list[Trade]", "交易记录"],
        ],
    )

    doc.add_heading("3.2.2 Position 数据结构", level=3)
    _table(
        doc,
        ["字段/属性", "类型", "说明"],
        [
            ["symbol", "Symbol", "标的代码"],
            ["quantity", "int", "持仓数量"],
            ["average_cost", "float", "平均成本"],
            ["realized_pnl", "float", "已实现盈亏"],
            ["last_price", "float", "最新市价"],
            ["market_value", "float (属性)", "市值 = quantity × last_price"],
            [
                "unrealized_pnl",
                "float (属性)",
                "未实现盈亏 = (last_price - average_cost) × quantity",
            ],
        ],
    )

    doc.add_heading("3.2.3 Trade 数据结构", level=3)
    _table(
        doc,
        ["字段", "类型", "说明"],
        [
            ["order_id", "int", "关联订单 ID"],
            ["timestamp", "datetime", "成交时间"],
            ["symbol", "Symbol", "标的代码"],
            ["side", "str", "买卖方向（buy / sell）"],
            ["price", "float", "成交价（含滑点）"],
            ["quantity", "int", "成交数量"],
            ["commission", "float", "佣金"],
            ["stamp_duty", "float", "印花税（仅卖出）"],
        ],
    )

    doc.add_heading("3.2.4 EquitySnapshot 数据结构", level=3)
    _table(
        doc,
        ["字段", "类型", "说明"],
        [
            ["timestamp", "datetime", "快照时间"],
            ["cash", "float", "当前现金"],
            ["position_value", "float", "持仓总市值"],
            ["total_equity", "float", "总权益 = cash + position_value"],
            ["unrealized_pnl", "float", "未实现盈亏"],
            ["realized_pnl", "float", "累计已实现盈亏"],
        ],
    )

    doc.add_heading("3.2.5 业绩归因算法", level=3)
    doc.add_paragraph(
        "PerformanceAttribution 通过回放交易记录逐笔计算每个品种的盈亏。"
        "关键点：卖出清仓后 average_cost 重置为 0，因此需要维护独立的运行时平均成本来正确计算每笔交易的盈亏。"
        "算法步骤：(1) 按品种分组交易记录；(2) 按时间顺序回放；(3) 买入时更新平均成本，卖出时计算盈亏。"
    )

    # --- 3.3 Strategy ---
    doc.add_heading("3.3 strategy 模块（策略）", level=2)
    doc.add_paragraph("功能：策略抽象基类、技术指标库、5 种内置策略。")
    doc.add_heading("3.3.1 Strategy 接口", level=3)
    doc.add_paragraph(
        "所有策略继承 Strategy 基类，实现 on_bar(bar: MarketData) 方法。策略通过产出 Signal（包含品种、方向、数量）来表达交易意图，不直接调用 Broker。"
    )
    doc.add_heading("3.3.2 PortfolioStrategy", level=3)
    doc.add_paragraph(
        "PortfolioStrategy 接收 dict[Symbol, StrategyFactory]，在 on_bar() 中根据 bar.symbol "
        "路由到对应的子策略实例。每个品种有独立的策略实例，各自维护指标状态，互不干扰。"
    )
    doc.add_heading("3.3.3 内置策略列表", level=3)
    _table(
        doc,
        ["策略", "标识", "算法概述", "参数"],
        [
            ["均线交叉", "ma_cross", "快线上穿慢线买入，下穿卖出", "fast(5), slow(20)"],
            ["趋势突破", "trend_breakout", "周线趋势+日线突破+放量确认", "breakout(20), stop(10)"],
            [
                "布林带回归",
                "bollinger_revert",
                "触及下轨+RSI超卖买入，回归中轨卖出",
                "bb_period(20), rsi(14)",
            ],
            ["组合策略", "combined", "趋势突破+布林带双策略竞争", "—"],
            ["动量策略", "momentum", "ROC动量+SMA趋势过滤", "roc(12), sma(30)"],
        ],
    )

    # --- 3.4 Risk ---
    doc.add_heading("3.4 risk 模块（风控）", level=2)
    doc.add_paragraph("功能：信号到订单的安检，8 条风控规则。")
    doc.add_heading("3.4.1 风控规则体系", level=3)
    _table(
        doc,
        ["规则", "名称", "类型", "说明", "默认参数"],
        [
            ["R1", "仓位上限", "单品种", "单品种市值 ≤ equity × max_position_pct", "95%"],
            ["R2", "手数校验", "单品种", "数量必须是 100 的整数倍", "100 股/手"],
            ["R3", "卖出校验", "单品种", "卖出量 ≤ 持仓量", "—"],
            ["R4", "单日止损", "单品种", "日浮亏超限时停止买入", "5%"],
            ["R5", "最大回撤", "单品种", "回撤超限时终止回测", "20%"],
            ["R6", "总仓位上限", "组合级", "所有持仓市值 ≤ equity × max_total_exposure", "80%"],
            ["R7", "单品种权重上限", "组合级", "单品种市值 ≤ equity × max_symbol_weight", "30%"],
            ["R8", "行业集中度", "组合级", "同行业市值 ≤ equity × max_sector_weight", "40%"],
        ],
    )
    doc.add_heading("3.4.2 超限处理策略", level=3)
    doc.add_paragraph(
        "与直接拒绝不同，本系统采用「缩减成交」策略：当买入信号触发风控时，"
        "自动缩减买入数量至合规范围（取 R1~R8 各规则允许的最大数量的最小值），"
        "然后向下取整到 100 的整数倍。如果取整后数量 < 100，则放弃该笔交易。"
    )

    # --- 3.5 Broker ---
    doc.add_heading("3.5 broker 模块（撮合）", level=2)
    doc.add_paragraph("功能：接收订单，模拟成交，产出 Trade。")
    doc.add_heading("3.5.1 SimulatedBroker", level=3)
    doc.add_paragraph(
        "以当前 bar 收盘价为基准价，叠加滑点后作为成交价。"
        "买入成交价 = 基准价 × (1 + slippage_rate)。"
        "卖出成交价 = 基准价 × (1 - slippage_rate)。"
        "佣金 = 成交额 × commission_rate（双向）。"
        "印花税 = 成交额 × stamp_duty_rate（仅卖出）。"
    )

    # --- 3.6 Backtest ---
    doc.add_heading("3.6 backtest 模块（回测引擎）", level=2)
    doc.add_paragraph("功能：事件循环驱动，协调所有组件完成一次完整回测。")
    doc.add_heading("3.6.1 引擎主循环", level=3)
    _code(
        doc,
        "for bar in data_feed:\n"
        "    strategy.on_bar(bar)           # 策略分析 → Signal\n"
        "    for signal in strategy.signals:\n"
        "        order = risk.check(signal)  # 风控检查 → Order\n"
        "        if order:\n"
        "            trade = broker.submit(order)  # 撮合 → Trade\n"
        "            portfolio.apply_trade(trade)  # 更新持仓\n"
        "    portfolio.update_market_price(symbol, price)\n"
        "    portfolio.snapshot(timestamp)   # 权益快照",
    )
    doc.add_heading("3.6.2 快照去重", level=3)
    doc.add_paragraph(
        "多品种模式下，同一交易日会收到多个 bar（每个品种一个）。"
        "引擎通过 _prev_date 跟踪上一笔 bar 的日期，只在日期变化时执行 snapshot，"
        "避免同一天重复记录权益快照。单品种模式下每个 bar 日期不同，行为不变。"
    )
    doc.add_heading("3.6.3 BacktestConfig", level=3)
    _table(
        doc,
        ["字段", "类型", "说明"],
        [
            ["symbol", "Symbol", "主品种代码"],
            ["symbols", "tuple[Symbol]", "多品种列表"],
            ["start_date", "date", "回测起始日"],
            ["end_date", "date", "回测结束日"],
            ["initial_cash", "float", "初始资金（默认 100,000）"],
            ["commission_rate", "float", "佣金率（默认 0.03%）"],
            ["stamp_duty_rate", "float", "印花税率（默认 0.1%）"],
            ["slippage_rate", "float", "滑点率（默认 0.1%）"],
        ],
    )
    doc.add_heading("3.6.4 BacktestResult", level=3)
    _table(
        doc,
        ["字段", "类型", "说明"],
        [
            ["config", "BacktestConfig", "回测配置"],
            ["portfolio", "Portfolio", "回测后的 Portfolio（含权益曲线和交易记录）"],
            ["bars_processed", "int", "处理的 bar 数量"],
            ["stopped_by_risk", "bool", "是否因风控终止"],
            ["warnings", "tuple[str]", "系统警告"],
            ["run_timestamp", "datetime", "回测执行时间"],
        ],
    )

    # --- 3.7 Execution ---
    doc.add_heading("3.7 execution 模块（应用层）", level=2)
    doc.add_paragraph("功能：组件装配、回测运行、组合优化、CLI 命令。")
    doc.add_heading("3.7.1 组合优化器", level=3)
    doc.add_paragraph("PortfolioOptimizer 提供三种权重分配方法：")
    _table(
        doc,
        ["方法", "算法", "适用场景"],
        [
            ["equal_weight", "1/N 等权", "无先验知识时的默认选择"],
            ["inverse_volatility", "w_i ∝ 1/σ_i", "低波动优先的保守配置"],
            ["risk_parity", "等风险贡献迭代法", "最均衡的风险分配"],
        ],
    )

    doc.add_heading("3.7.2 风险平价算法（Spinu 2013）", level=3)
    doc.add_paragraph(
        "求解凸优化：min (1/2) y^TΣy - (1/N)Σln(y_i)，最优解满足 y_i × (Σy)_i = 1/N。"
        "使用对数变换 y_i = exp(z_i) 确保正定性，梯度下降迭代求解。"
        "初始化为逆波动率权重，通常 500 次迭代内收敛。"
    )

    doc.add_heading("3.7.3 PortfolioMetrics", level=3)
    _table(
        doc,
        ["指标", "计算公式", "说明"],
        [
            ["total_return", "(final / initial - 1) × 100", "总收益率（%）"],
            ["annual_return", "((final/initial)^(245/days) - 1) × 100", "年化收益率（%）"],
            ["annual_volatility", "std(daily_returns) × √245 × 100", "年化波动率（%）"],
            ["max_drawdown", "max((peak - trough) / peak)", "最大回撤（0~1）"],
            ["sharpe_ratio", "mean(excess) × √245 / std(excess)", "夏普比率"],
            ["sortino_ratio", "mean(daily - rf) × 245 / downside_std", "Sortino 比率"],
            ["calmar_ratio", "annual_return / (max_drawdown × 100)", "Calmar 比率"],
            ["diversification_ratio", "avg_individual_vol / portfolio_vol", "分散化比率"],
        ],
    )

    # --- 3.8 Reporting ---
    doc.add_heading("3.8 reporting 模块（报告）", level=2)
    doc.add_paragraph("功能：将 BacktestResult 转化为自包含 HTML 报告。")
    doc.add_paragraph("ChineseReporter：单品种报告，含权益曲线、交易记录、绩效指标。")
    doc.add_paragraph(
        "PortfolioReporter：组合报告，新增指标卡片、行业分布饼图、相关性热力图、逐品种归因表、最佳/最差品种。"
    )
    doc.add_paragraph("所有图表使用 matplotlib 生成，嵌入为 base64 PNG，报告为单文件自包含。")

    doc.add_page_break()

    # ====== 4. 数据设计 ======
    doc.add_heading("4. 数据设计", level=1)

    doc.add_heading("4.1 数据存储", level=2)
    doc.add_paragraph("所有数据以 Parquet 格式存储在本地文件系统中。")
    _table(
        doc,
        ["目录", "文件格式", "说明"],
        [
            ["data/raw/", "{symbol}_day.parquet", "原始 K 线数据（不复权）"],
            ["data/adjusted/", "{symbol}_day.parquet", "复权后的 K 线数据"],
            ["data/reports/", "{symbol}_{start}_{end}/", "回测报告目录"],
        ],
    )

    doc.add_heading("4.2 Parquet 文件结构", level=2)
    _table(
        doc,
        ["列名", "类型", "说明"],
        [
            ["date", "str", "交易日期（YYYY-MM-DD）"],
            ["open", "float64", "开盘价"],
            ["high", "float64", "最高价"],
            ["low", "float64", "最低价"],
            ["close", "float64", "收盘价"],
            ["volume", "float64", "成交量"],
            ["amount", "float64", "成交额"],
        ],
    )

    doc.add_heading("4.3 行业分类数据", level=2)
    doc.add_paragraph(
        "内置申万一级行业分类映射，覆盖约 40 只常见 A 股。"
        '分类优先级：(1) 精确代码匹配 → (2) 代码前缀规则 → (3) ETF/指数判断 → (4) 返回"未知"。'
        "支持通过构造函数传入额外映射扩展。"
    )

    doc.add_page_break()

    # ====== 5. 接口设计 ======
    doc.add_heading("5. 接口设计", level=1)

    doc.add_heading("5.1 CLI 接口", level=2)
    _table(
        doc,
        ["命令", "入口函数", "说明"],
        [
            ["qs download", "download()", "下载 K 线数据"],
            ["qs run-backtest", "run_backtest()", "单品种回测"],
            ["qs batch-backtest", "batch_backtest()", "批量回测"],
            ["qs walk-forward", "walk_forward()", "Walk-Forward 验证"],
            ["qs portfolio-backtest", "portfolio_backtest()", "组合回测"],
        ],
    )

    doc.add_heading("5.2 模块间接口", level=2)
    _table(
        doc,
        ["调用方", "被调用方", "接口", "数据流向"],
        [
            ["BacktestEngine", "Strategy", "on_bar(bar) → signals", "MarketData → Signal"],
            [
                "BacktestEngine",
                "RiskManager",
                "check(signal, portfolio, price) → Order",
                "Signal → Order",
            ],
            ["BacktestEngine", "Broker", "submit(order, price) → Trade", "Order → Trade"],
            ["BacktestEngine", "Portfolio", "apply_trade(trade)", "Trade → 持仓更新"],
            [
                "BacktestEngine",
                "Portfolio",
                "update_market_price(symbol, price)",
                "价格 → 市值更新",
            ],
            ["BacktestEngine", "Portfolio", "snapshot(timestamp)", "时间 → 权益快照"],
        ],
    )

    doc.add_heading("5.3 模块依赖规则", level=2)
    _table(
        doc,
        ["模块", "可依赖", "不可依赖"],
        [
            ["commons", "标准库", "所有业务模块"],
            ["storage", "commons", "所有业务模块"],
            ["market", "commons, storage", "strategy, broker, risk, backtest, execution"],
            ["portfolio", "commons, market", "strategy, broker, risk, backtest, execution"],
            ["broker", "commons, market, portfolio", "strategy, risk, backtest, execution"],
            ["risk", "commons, market, portfolio, broker", "strategy, backtest, execution"],
            ["strategy", "commons, market, portfolio", "broker, risk, backtest, execution"],
            ["backtest", "所有领域模块", "execution, reporting"],
            [
                "reporting",
                "commons, portfolio, storage, market, backtest, execution",
                "strategy, broker, risk",
            ],
            ["execution", "所有模块", "—"],
        ],
    )
    doc.add_paragraph("依赖规则通过 import-linter 在 CI 中强制校验。")

    doc.add_page_break()

    # ====== 6. 测试方案 ======
    doc.add_heading("6. 测试方案", level=1)

    doc.add_heading("6.1 测试策略", level=2)
    doc.add_paragraph("采用测试金字塔策略：大量单元测试 + 适量集成测试 + 少量 E2E 测试。")
    _table(
        doc,
        ["测试类型", "数量", "覆盖范围", "工具"],
        [
            ["单元测试", "500+", "每个类/函数独立测试", "pytest"],
            ["集成测试", "30+", "跨模块协作（引擎+策略+撮合+风控）", "pytest"],
            ["E2E 测试", "15+", "CLI 完整流程", "pytest + Click CliRunner"],
        ],
    )

    doc.add_heading("6.2 关键测试场景", level=2)
    _table(
        doc,
        ["编号", "场景", "类型", "验证内容"],
        [
            ["T1", "均线策略 2 年回测", "E2E", "报告生成正确，权益曲线连续"],
            ["T2", "卖出超过持仓时风控拒绝", "单元", "R3 规则正确拦截"],
            ["T3", "买入数量非 100 整数倍自动调整", "单元", "R2 规则向下取整"],
            ["T4", "单日亏损触发停止", "单元", "R4 规则正确触发"],
            ["T5", "最大回撤触发终止", "集成", "R5 规则终止回测"],
            ["T6", "3 品种组合回测共享资金", "集成", "共享 Portfolio 正确分配"],
            ["T7", "行业集中度限制减少交易", "集成", "R8 规则有效约束"],
            ["T8", "相关性矩阵计算", "单元", "Pearson 系数正确"],
            ["T9", "风险平价权重等风险贡献", "单元", "各品种 RC_i ≈ 1/N"],
            ["T10", "优化器约束执行", "单元", "权重/行业约束正确应用"],
        ],
    )

    doc.add_heading("6.3 质量门禁", level=2)
    _table(
        doc,
        ["检查项", "工具", "要求"],
        [
            ["全量测试通过", "pytest", "531+ 测试 0 失败"],
            ["代码规范", "ruff", "0 错误"],
            ["类型检查", "mypy", "核心域 strict 模式通过"],
            ["依赖合约", "import-linter", "8 个合约全部通过"],
        ],
    )

    doc.add_page_break()

    # ====== 7. 限制与扩展 ======
    doc.add_heading("7. 限制与待扩展项", level=1)
    _table(
        doc,
        ["项目", "当前状态", "计划"],
        [
            ["数据源", "仅 BaoStock", "可扩展 AkShare / Tushare"],
            ["时间框架", "日线/周线", "可扩展分钟线"],
            ["交易市场", "A 股", "可扩展港股/美股"],
            ["撮合方式", "收盘价+固定滑点", "可扩展逐笔撮合"],
            ["回测/实盘", "仅回测", "Phase 3 统一回测与实盘"],
            ["多品种处理", "停牌日 bar 不 yield", "可扩展为填充上一日价格"],
        ],
    )

    # ====== 附录 ======
    doc.add_page_break()
    doc.add_heading("附录 A：术语表", level=1)
    _table(
        doc,
        ["术语", "英文", "含义"],
        [
            ["K 线", "Candlestick", "记录一段时间内开盘/最高/最低/收盘价的数据结构"],
            ["回测", "Backtest", "用历史数据验证策略表现"],
            ["回撤", "Drawdown", "从权益最高点到最低点的跌幅"],
            ["夏普比率", "Sharpe Ratio", "每承担 1 单位风险获得的超额收益"],
            ["Sortino 比率", "Sortino Ratio", "只惩罚下行风险的夏普比率变体"],
            ["相关性矩阵", "Correlation Matrix", "品种间收益率的相关系数矩阵"],
            ["风险平价", "Risk Parity", "每个品种对组合风险的贡献相等的权重分配方法"],
            ["HHI 指数", "Herfindahl Index", "行业集中度指标，1/N 为均匀，1.0 为完全集中"],
            ["Walk-Forward", "滚动验证", "按时间窗口滚动测试策略泛化能力"],
            ["归因分析", "Attribution", "分析每个品种对组合收益的贡献"],
            ["均值回归", "Mean Reversion", "价格偏离均值后回归的趋势"],
            ["ATR", "Average True Range", "平均真实波幅，用于衡量波动性"],
            ["RSI", "Relative Strength Index", "相对强弱指标，衡量超买/超卖"],
            ["布林带", "Bollinger Bands", "基于标准差的波动通道"],
        ],
    )

    path = "docs/qs_详细设计说明书.docx"
    doc.save(path)
    return path


if __name__ == "__main__":
    p = build_design_doc()
    print(f"详细设计说明书已生成: {p}")
