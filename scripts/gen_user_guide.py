"""生成用户使用手册 Word 文档。"""

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


def _set_cell_shading(cell, color: str) -> None:
    shading = cell._element.get_or_add_tcPr()
    shading_elm = shading.makeelement(
        qn("w:shd"),
        {
            qn("w:fill"): color,
            qn("w:val"): "clear",
        },
    )
    shading.append(shading_elm)


def _add_table(doc, headers, rows, col_widths=None):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    # 表头
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = h
        for p in cell.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in p.runs:
                run.bold = True
                run.font.size = Pt(10)
        _set_cell_shading(cell, "E8F0FE")

    # 数据行
    for r_idx, row in enumerate(rows):
        for c_idx, val in enumerate(row):
            cell = table.rows[r_idx + 1].cells[c_idx]
            cell.text = str(val)
            for p in cell.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(10)

    return table


def build_user_guide():
    doc = Document()

    # 页边距
    for section in doc.sections:
        section.top_margin = Cm(2.5)
        section.bottom_margin = Cm(2.5)
        section.left_margin = Cm(2.8)
        section.right_margin = Cm(2.8)

    # 标题样式
    style = doc.styles["Title"]
    style.font.size = Pt(22)
    style.font.color.rgb = RGBColor(0x1A, 0x73, 0xE8)

    # ===================== 封面 =====================
    for _ in range(6):
        doc.add_paragraph()

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("qs 量化回测系统")
    run.font.size = Pt(28)
    run.bold = True
    run.font.color.rgb = RGBColor(0x1A, 0x73, 0xE8)

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run("用户使用手册")
    run.font.size = Pt(20)
    run.font.color.rgb = RGBColor(0x5F, 0x63, 0x68)

    doc.add_paragraph()
    doc.add_paragraph()

    info = doc.add_paragraph()
    info.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = info.add_run("版本 2.0\n2026 年 6 月")
    run.font.size = Pt(12)
    run.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)

    doc.add_page_break()

    # ===================== 目录页 =====================
    doc.add_heading("目录", level=1)
    toc_items = [
        "1. 系统概述",
        "2. 功能总览",
        "3. 数据下载",
        "4. 单品种回测",
        "5. 批量回测",
        "6. Walk-Forward 验证",
        "7. 多品种组合回测",
        "8. 策略说明",
        "9. 风控规则",
        "10. 报告解读",
        "11. 常见问题",
    ]
    for item in toc_items:
        p = doc.add_paragraph(item)
        p.paragraph_format.space_after = Pt(4)
        for run in p.runs:
            run.font.size = Pt(11)

    doc.add_page_break()

    # ===================== 1. 系统概述 =====================
    doc.add_heading("1. 系统概述", level=1)
    doc.add_paragraph(
        "qs 是一款面向 A 股市场的量化回测系统，支持单品种回测、多品种组合回测、"
        "批量回测和 Walk-Forward 验证。系统提供 4 种内置策略、8 条风控规则、"
        "完整的 HTML 报告和组合优化功能。"
    )
    doc.add_paragraph("本手册面向系统使用者，按功能模块逐一说明操作方法和输出解读。")

    # ===================== 2. 功能总览 =====================
    doc.add_heading("2. 功能总览", level=1)
    _add_table(
        doc,
        ["功能", "命令", "说明"],
        [
            ["数据下载", "qs download", "从数据源下载 A 股 K 线数据"],
            ["单品种回测", "qs run-backtest", "对单只股票运行策略回测"],
            ["批量回测", "qs batch-backtest", "多只股票同时回测并排名"],
            ["滚动验证", "qs walk-forward", "Walk-Forward 滚动窗口验证"],
            ["组合回测", "qs portfolio-backtest", "多品种共享资金池组合回测"],
        ],
    )

    doc.add_page_break()

    # ===================== 3. 数据下载 =====================
    doc.add_heading("3. 数据下载", level=1)
    doc.add_heading("3.1 功能说明", level=2)
    doc.add_paragraph(
        "从 BaoStock 数据源下载 A 股 K 线数据，存储为本地 Parquet 文件。支持日线和周线两种时间框架。"
    )

    doc.add_heading("3.2 命令格式", level=2)
    p = doc.add_paragraph()
    run = p.add_run(
        "qs download --symbol <代码> --start <起始日> --end <结束日> [--timeframe day|week]"
    )
    run.font.name = "Courier New"
    run.font.size = Pt(10)

    doc.add_heading("3.3 参数说明", level=2)
    _add_table(
        doc,
        ["参数", "必填", "类型", "默认值", "说明"],
        [
            ["--symbol", "是", "字符串", "—", "A 股代码，如 600519（贵州茅台）、000858（五粮液）"],
            ["--start", "是", "字符串", "—", "起始日期，格式 YYYY-MM-DD"],
            ["--end", "是", "字符串", "—", "结束日期，格式 YYYY-MM-DD"],
            ["--timeframe", "否", "字符串", "day", "时间框架：day（日线）或 week（周线）"],
        ],
    )

    doc.add_heading("3.4 使用示例", level=2)
    examples = [
        (
            "下载贵州茅台 2023-2025 日线数据",
            "qs download --symbol 600519 --start 2023-01-01 --end 2025-06-01",
        ),
        (
            "下载五粮液周线数据",
            "qs download --symbol 000858 --start 2023-01-01 --end 2025-06-01 --timeframe week",
        ),
    ]
    for desc, cmd in examples:
        p = doc.add_paragraph()
        run = p.add_run(desc + "：")
        run.bold = True
        p = doc.add_paragraph()
        run = p.add_run(cmd)
        run.font.name = "Courier New"
        run.font.size = Pt(10)

    doc.add_heading("3.5 输出说明", level=2)
    doc.add_paragraph(
        "数据保存在 data/raw/ 目录下，文件格式为 {代码}_day.parquet 或 {代码}_week.parquet。"
    )
    doc.add_paragraph("下载完成后显示：标的代码、时间范围和记录条数。")

    doc.add_page_break()

    # ===================== 4. 单品种回测 =====================
    doc.add_heading("4. 单品种回测", level=1)
    doc.add_heading("4.1 功能说明", level=2)
    doc.add_paragraph(
        "对单只 A 股运行指定策略的回测，生成包含权益曲线、交易记录和绩效指标的 HTML 报告。"
    )

    doc.add_heading("4.2 命令格式", level=2)
    p = doc.add_paragraph()
    run = p.add_run(
        "qs run-backtest --symbol <代码> --start <起始日> --end <结束日>\n"
        "  [--strategy <策略>] [--fast <快线>] [--slow <慢线>]\n"
        "  [--cash <资金>] [--output <目录>]"
    )
    run.font.name = "Courier New"
    run.font.size = Pt(10)

    doc.add_heading("4.3 参数说明", level=2)
    _add_table(
        doc,
        ["参数", "必填", "类型", "默认值", "说明"],
        [
            ["--symbol", "是", "字符串", "—", "标的代码"],
            ["--start", "是", "字符串", "—", "回测起始日（YYYY-MM-DD）"],
            ["--end", "是", "字符串", "—", "回测结束日（YYYY-MM-DD）"],
            ["--strategy", "否", "字符串", "ma_cross", "策略名称（详见第 8 章）"],
            ["--fast", "否", "整数", "5", "快线周期（仅 ma_cross 策略）"],
            ["--slow", "否", "整数", "20", "慢线周期（仅 ma_cross 策略）"],
            ["--cash", "否", "浮点数", "100000", "初始资金（元）"],
            ["--output", "否", "路径", "自动", "报告输出目录"],
        ],
    )

    doc.add_heading("4.4 使用示例", level=2)
    examples = [
        ("默认参数回测", "qs run-backtest --symbol 600519 --start 2023-01-01 --end 2025-06-01"),
        (
            "自定义均线参数",
            "qs run-backtest --symbol 600519 --start 2023-01-01 --end 2025-06-01 --fast 10 --slow 30",
        ),
        (
            "使用趋势突破策略",
            "qs run-backtest --symbol 600519 --start 2023-01-01 --end 2025-06-01 --strategy trend_breakout --cash 500000",
        ),
    ]
    for desc, cmd in examples:
        p = doc.add_paragraph()
        run = p.add_run(desc + "：")
        run.bold = True
        p = doc.add_paragraph()
        run = p.add_run(cmd)
        run.font.name = "Courier New"
        run.font.size = Pt(10)

    doc.add_heading("4.5 输出说明", level=2)
    doc.add_paragraph("终端输出回测摘要（处理 bar 数量和报告路径）。")
    doc.add_paragraph("输出目录包含以下文件：")
    _add_table(
        doc,
        ["文件", "说明"],
        [
            ["report.html", "HTML 报告（权益曲线 + 交易记录 + 绩效指标）"],
            ["equity.csv", "权益曲线数据"],
            ["trades.csv", "交易记录"],
        ],
    )

    doc.add_page_break()

    # ===================== 5. 批量回测 =====================
    doc.add_heading("5. 批量回测", level=1)
    doc.add_heading("5.1 功能说明", level=2)
    doc.add_paragraph(
        "对多只股票同时运行策略回测，按收益率等指标汇总排名。适用于快速筛选优质标的。"
    )

    doc.add_heading("5.2 命令格式", level=2)
    p = doc.add_paragraph()
    run = p.add_run(
        "qs batch-backtest --start <起始日> --end <结束日>\n"
        "  [--symbols <列表>] [--screen] [--strategy <策略>]\n"
        "  [--cash <资金>] [--output <目录>]"
    )
    run.font.name = "Courier New"
    run.font.size = Pt(10)

    doc.add_heading("5.3 参数说明", level=2)
    _add_table(
        doc,
        ["参数", "必填", "类型", "默认值", "说明"],
        [
            ["--start", "是", "字符串", "—", "回测起始日"],
            ["--end", "是", "字符串", "—", "回测结束日"],
            ["--symbols", "否*", "字符串", "—", "标的列表，逗号分隔（如 600519,000858）"],
            ["--screen", "否*", "标志", "—", "使用自动筛选器选择候选标的"],
            ["--strategy", "否", "字符串", "trend_breakout", "策略名称"],
            ["--cash", "否", "浮点数", "100000", "初始资金"],
            ["--output", "否", "路径", "自动", "报告输出目录"],
        ],
    )
    doc.add_paragraph("* --symbols 和 --screen 必须指定其中一个。")

    doc.add_heading("5.4 使用示例", level=2)
    p = doc.add_paragraph()
    run = p.add_run("指定标的批量回测：")
    run.bold = True
    p = doc.add_paragraph()
    run = p.add_run(
        "qs batch-backtest --symbols 600519,000858,002415,300750 --start 2024-01-01 --end 2025-06-01"
    )
    run.font.name = "Courier New"
    run.font.size = Pt(10)

    doc.add_heading("5.5 输出说明", level=2)
    doc.add_paragraph("终端输出排名表格，包含以下列：")
    _add_table(
        doc,
        ["列名", "说明"],
        [
            ["标的", "股票代码"],
            ["评级", "综合评级"],
            ["收益率", "总收益率"],
            ["回撤", "最大回撤"],
            ["交易", "交易笔数"],
            ["胜率", "盈利交易占比"],
            ["年化", "年化收益率"],
            ["超额", "相对基准的超额收益"],
        ],
    )

    doc.add_page_break()

    # ===================== 6. Walk-Forward =====================
    doc.add_heading("6. Walk-Forward 验证", level=1)
    doc.add_heading("6.1 功能说明", level=2)
    doc.add_paragraph(
        "Walk-Forward 验证将历史数据按时间顺序分为多个训练/测试窗口。"
        "在每个窗口中，用训练期数据确定策略参数，在测试期验证效果。"
        "这能检验策略是否具有泛化能力（而非对历史数据过拟合）。"
    )

    doc.add_heading("6.2 命令格式", level=2)
    p = doc.add_paragraph()
    run = p.add_run(
        "qs walk-forward --symbol <代码> --start <起始日> --end <结束日>\n"
        "  [--strategy <策略>] [--train-months <月>] [--test-months <月>]"
    )
    run.font.name = "Courier New"
    run.font.size = Pt(10)

    doc.add_heading("6.3 参数说明", level=2)
    _add_table(
        doc,
        ["参数", "必填", "类型", "默认值", "说明"],
        [
            ["--symbol", "是", "字符串", "—", "标的代码"],
            ["--start", "是", "字符串", "—", "总起始日"],
            ["--end", "是", "字符串", "—", "总结束日"],
            ["--strategy", "否", "字符串", "trend_breakout", "策略名称"],
            ["--train-months", "否", "整数", "24", "训练窗口月数"],
            ["--test-months", "否", "整数", "6", "测试窗口月数"],
        ],
    )

    doc.add_heading("6.4 使用示例", level=2)
    p = doc.add_paragraph()
    run = p.add_run("qs walk-forward --symbol 600519 --start 2020-01-01 --end 2025-06-01")
    run.font.name = "Courier New"
    run.font.size = Pt(10)

    doc.add_heading("6.5 输出说明", level=2)
    _add_table(
        doc,
        ["指标", "说明"],
        [
            ["窗口数", "划分的训练/测试窗口数量"],
            ["平均测试收益", "所有测试窗口的平均收益率"],
            ["正收益窗口占比", "测试期盈利的窗口比例"],
            ["训练-测试一致性", "训练期与测试期表现一致的比率"],
            ["评级分布", "各窗口评级的统计分布"],
        ],
    )

    doc.add_page_break()

    # ===================== 7. 组合回测 =====================
    doc.add_heading("7. 多品种组合回测", level=1)
    doc.add_heading("7.1 功能说明", level=2)
    doc.add_paragraph(
        "对多只股票进行组合回测，所有品种共享一个资金池。"
        "系统自动执行组合级风控（总仓位上限、单品种权重上限、行业集中度限制），"
        "并生成包含权益曲线、行业分布、相关性热力图和逐品种归因的综合 HTML 报告。"
    )

    doc.add_heading("7.2 命令格式", level=2)
    p = doc.add_paragraph()
    run = p.add_run(
        "qs portfolio-backtest --symbols <列表> --start <起始日> --end <结束日>\n"
        "  [--strategy <策略>] [--cash <资金>] [--output <目录>]"
    )
    run.font.name = "Courier New"
    run.font.size = Pt(10)

    doc.add_heading("7.3 参数说明", level=2)
    _add_table(
        doc,
        ["参数", "必填", "类型", "默认值", "说明"],
        [
            ["--symbols", "是", "字符串", "—", "标的列表，逗号分隔，至少 2 个品种"],
            ["--start", "是", "字符串", "—", "回测起始日"],
            ["--end", "是", "字符串", "—", "回测结束日"],
            ["--strategy", "否", "字符串", "ma_cross", "策略名称"],
            ["--cash", "否", "浮点数", "500000", "初始资金"],
            ["--output", "否", "路径", "自动", "报告输出目录"],
        ],
    )

    doc.add_heading("7.4 使用示例", level=2)
    p = doc.add_paragraph()
    run = p.add_run(
        "qs portfolio-backtest --symbols 600519,000858,002415,300750 \\\n  --start 2023-06-01 --end 2025-06-01 --cash 500000"
    )
    run.font.name = "Courier New"
    run.font.size = Pt(10)

    doc.add_heading("7.5 输出说明", level=2)
    doc.add_paragraph("终端输出摘要：")
    p = doc.add_paragraph()
    run = p.add_run(
        "品种: 4 个 | Bars: 488\n"
        "总收益: +14.80% | 年化: +10.49%\n"
        "夏普: 0.48 | 回撤: 19.86%\n"
        "交易: 31 笔\n"
        "报告 → data/reports/portfolio_2023-06-01_2025-06-01/portfolio_report.html"
    )
    run.font.name = "Courier New"
    run.font.size = Pt(10)

    doc.add_paragraph()
    doc.add_paragraph("HTML 报告包含以下内容：")
    _add_table(
        doc,
        ["模块", "内容"],
        [
            [
                "指标卡片",
                "总收益率、年化收益率、最大回撤、夏普比率、Sortino 比率、年化波动率、分散化比率、交易笔数",
            ],
            ["权益曲线", "组合总权益随时间的变化图"],
            ["行业分布", "当前持仓的行业分布饼图"],
            ["相关性热力图", "品种间日收益率 Pearson 相关系数矩阵"],
            ["逐品种归因", "每个品种的收益贡献、收益率、已实现/未实现盈亏、交易笔数、权重"],
            ["最佳/最差", "贡献最大和拖累最大的品种"],
            ["交易记录", "按时间排列的交易明细"],
        ],
    )

    doc.add_page_break()

    # ===================== 8. 策略说明 =====================
    doc.add_heading("8. 策略说明", level=1)

    strategies = [
        {
            "name": "ma_cross（均线交叉）",
            "id": "ma_cross",
            "desc": "经典双均线交叉策略。快线上穿慢线时买入（金叉），快线下穿慢线时卖出（死叉）。",
            "params": [
                ["--fast", "快线周期", "5"],
                ["--slow", "慢线周期", "20"],
            ],
            "适用": "趋势明显的市场，适合中长期投资",
        },
        {
            "name": "trend_breakout（趋势突破）",
            "id": "trend_breakout",
            "desc": "结合周线趋势判断和日线突破的策略。周线多头排列确认趋势方向，日线突破 N 日高点且放量确认入场，跌破低点止损。",
            "params": [],
            "适用": "趋势行情中的突破交易",
        },
        {
            "name": "bollinger_revert（布林带回归）",
            "id": "bollinger_revert",
            "desc": "基于布林带和 RSI 的均值回归策略。价格触及下轨且 RSI 超卖时买入，回归中轨时获利出场。使用 ATR 控制仓位和移动止损。",
            "params": [],
            "适用": "震荡市场的低买高卖",
        },
        {
            "name": "combined（组合策略）",
            "id": "combined",
            "desc": "趋势突破和布林带回归双策略竞争。同方向信号取较大仓位，单一信号直接采用。兼顾趋势跟踪和均值回归。",
            "params": [],
            "适用": "不确定市场风格时的稳健选择",
        },
    ]

    for s in strategies:
        doc.add_heading(f"8.{strategies.index(s) + 1} {s['name']}", level=2)
        doc.add_paragraph(f"策略标识：{s['id']}")
        doc.add_paragraph(f"策略原理：{s['desc']}")
        if s["params"]:
            doc.add_paragraph("可调参数：")
            _add_table(
                doc,
                ["参数", "说明", "默认值"],
                s["params"],
            )
        doc.add_paragraph(f"适用场景：{s['适用']}")

    doc.add_page_break()

    # ===================== 9. 风控规则 =====================
    doc.add_heading("9. 风控规则", level=1)
    doc.add_paragraph("系统内置 8 条风控规则，自动在交易执行前进行检查。")

    doc.add_heading("9.1 基础风控（单品种回测）", level=2)
    _add_table(
        doc,
        ["规则", "名称", "说明", "默认值"],
        [
            ["R1", "仓位上限", "单品种投资额不超过权益的指定比例", "95%"],
            ["R2", "手数校验", "交易数量必须是 100 的整数倍（A 股规则）", "100 股/手"],
            ["R3", "卖出校验", "卖出数量不超过持仓量（禁止做空）", "—"],
            ["R4", "单日止损", "当日浮亏超过阈值时停止买入", "5%"],
            ["R5", "最大回撤", "回撤超过阈值时终止整个回测", "20%"],
        ],
    )

    doc.add_heading("9.2 组合风控（组合回测）", level=2)
    doc.add_paragraph("在基础风控之上，组合回测额外执行以下规则：")
    _add_table(
        doc,
        ["规则", "名称", "说明", "默认值"],
        [
            ["R6", "总仓位上限", "所有持仓市值不超过权益的指定比例", "80%"],
            ["R7", "单品种权重上限", "单品种市值不超过权益的指定比例", "30%"],
            ["R8", "行业集中度", "同一行业持仓市值不超过权益的指定比例", "40%"],
        ],
    )
    doc.add_paragraph(
        "说明：超限时系统自动缩减买入数量（而非直接拒绝），让策略尽可能成交。"
        "买入后因股价上涨导致的权重超过上限不会触发强制卖出。"
    )

    doc.add_page_break()

    # ===================== 10. 报告解读 =====================
    doc.add_heading("10. 报告解读", level=1)

    doc.add_heading("10.1 核心指标", level=2)
    _add_table(
        doc,
        ["指标", "含义", "参考标准"],
        [
            ["总收益率", "从初始资金到期末的总收益百分比", "—"],
            ["年化收益率", "按年计算的复合收益率", "—"],
            ["最大回撤", "从最高点到最低点的最大跌幅", "< 20% 可接受，< 10% 优秀"],
            ["夏普比率", "每承担 1 单位风险获得的超额收益", "> 0.5 较好，> 1.0 优秀"],
            ["Sortino 比率", "只惩罚下行风险的夏普比率变体", "通常高于夏普"],
            ["胜率", "盈利交易占总交易的比例", "> 50% 为正期望"],
            ["盈亏比", "平均盈利 / 平均亏损", "> 1.5 较好"],
            ["Calmar 比率", "年化收益 / 最大回撤", "> 1.0 优秀"],
        ],
    )

    doc.add_heading("10.2 组合专属指标", level=2)
    _add_table(
        doc,
        ["指标", "含义", "参考标准"],
        [
            ["分散化比率", "等权组合波动率 / 实际组合波动率", "> 1.0 说明分散有效"],
            ["平均相关系数", "品种间相关系数的平均值", "< 0.3 分散效果好"],
        ],
    )

    doc.add_heading("10.3 评级体系", level=2)
    _add_table(
        doc,
        ["评级", "条件", "含义"],
        [
            ["A+", "年化 > 20% 且回撤 < 10%", "极优"],
            ["A", "年化 > 15% 且回撤 < 15%", "优秀"],
            ["B+", "年化 > 10% 且回撤 < 20%", "良好"],
            ["B", "年化 > 5%", "一般"],
            ["C", "年化 > 0%", "较差"],
            ["D", "年化 ≤ 0%", "亏损"],
        ],
    )

    doc.add_page_break()

    # ===================== 11. 常见问题 =====================
    doc.add_heading("11. 常见问题", level=1)

    faqs = [
        (
            'Q: 回测报错"没有可用的数据"怎么办？',
            "请先运行 qs download 命令下载对应品种的数据。数据保存在 data/raw/ 目录下。",
        ),
        (
            "Q: 如何选择策略？",
            "趋势明显的市场推荐 trend_breakout，震荡市场推荐 bollinger_revert，不确定时可用 combined。ma_cross 适合入门和快速验证。",
        ),
        (
            "Q: 回测结果是否代表未来收益？",
            "不代表。回测基于历史数据，过去的表现不保证未来。建议使用 walk-forward 验证检验策略的泛化能力。",
        ),
        (
            "Q: 组合回测至少需要几个品种？",
            "至少 2 个。建议 3-5 个品种，来自不同行业，以获得更好的分散效果。",
        ),
        (
            "Q: 报告中权重超过上限是怎么回事？",
            "买入时风控会限制在 30% 以内，但买入后股价上涨可能导致权重超过上限。这是正常的市场行为，系统不会强制卖出。",
        ),
    ]
    for q, a in faqs:
        p = doc.add_paragraph()
        run = p.add_run(q)
        run.bold = True
        doc.add_paragraph(a)

    # 保存
    path = "docs/qs_用户使用手册.docx"
    doc.save(path)
    return path


if __name__ == "__main__":
    path = build_user_guide()
    print(f"用户使用手册已生成: {path}")
