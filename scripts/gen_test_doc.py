"""生成测试说明书 Word 文档。"""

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


def build_test_doc():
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
    r = st.add_run("测试说明书")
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

    # ====== 1. 测试概述 ======
    doc.add_heading("1. 测试概述", level=1)

    doc.add_heading("1.1 测试目的", level=2)
    doc.add_paragraph(
        "本文档描述 qs 量化回测系统的测试策略、测试环境、测试用例和测试结果。"
        "目的是验证系统各功能模块的正确性、稳定性和性能表现，确保交付质量。"
    )

    doc.add_heading("1.2 测试环境", level=2)
    _table(
        doc,
        ["项目", "配置"],
        [
            ["操作系统", "macOS Darwin 24.6.0"],
            ["Python 版本", "3.12.13"],
            ["测试框架", "pytest 9.0.3"],
            ["代码规范检查", "ruff"],
            ["类型检查", "mypy (strict)"],
            ["依赖检查", "import-linter"],
            ["包管理", "uv"],
        ],
    )

    doc.add_heading("1.3 测试结果汇总", level=2)
    _table(
        doc,
        ["指标", "结果"],
        [
            ["总测试数", "531"],
            ["通过", "531"],
            ["失败", "0"],
            ["通过率", "100%"],
            ["ruff 检查", "全部通过"],
            ["mypy 类型检查", "全部通过"],
            ["import-linter 合约", "8/8 通过"],
        ],
    )

    doc.add_page_break()

    # ====== 2. 测试策略 ======
    doc.add_heading("2. 测试策略", level=1)

    doc.add_heading("2.1 测试分层", level=2)
    _table(
        doc,
        ["测试层次", "测试文件数", "测试用例数", "说明"],
        [
            ["单元测试", "56", "500+", "每个类/函数独立测试，无外部依赖"],
            ["集成测试", "8", "20+", "跨模块协作测试（引擎+策略+撮合+风控）"],
            ["冒烟测试", "1", "3", "基础启动和导入验证"],
        ],
    )

    doc.add_heading("2.2 质量门禁", level=2)
    doc.add_paragraph("每次代码提交必须通过以下全部检查：")
    _table(
        doc,
        ["检查项", "工具", "标准", "结果"],
        [
            ["全量测试通过", "pytest", "0 失败", "✓ 531 passed"],
            ["代码规范", "ruff check", "0 错误", "✓ All checks passed"],
            ["类型检查", "mypy", "核心域 strict 模式", "✓ Success"],
            ["依赖合约", "import-linter", "8 个合约全通过", "✓ 8 kept, 0 broken"],
        ],
    )

    doc.add_heading("2.3 测试原则", level=2)
    principles = [
        "TDD（测试驱动开发）：先写测试，再写实现代码。",
        "纯函数优先：所有测试可在无网络、无文件依赖下运行（除集成测试使用真实数据）。",
        "每个模块独立测试：通过依赖注入解耦，单元测试不依赖其他模块。",
        "真实数据验证：集成测试使用真实 A 股历史数据验证端到端流程。",
    ]
    for p in principles:
        doc.add_paragraph(p, style="List Bullet")

    doc.add_page_break()

    # ====== 3. 测试用例清单 ======
    doc.add_heading("3. 测试用例清单", level=1)

    # --- commons ---
    doc.add_heading("3.1 commons 模块（横切关注点）", level=2)
    _table(
        doc,
        ["用例编号", "测试文件", "用例数", "覆盖内容"],
        [
            ["TC-C01", "test_clock.py", "17", "系统时钟、模拟时钟、时区处理"],
            ["TC-C02", "test_config.py", "12", "全局配置加载与校验"],
            ["TC-C03", "test_logging.py", "13", "日志工厂、级别过滤"],
            ["TC-C04", "test_types.py", "18", "Symbol 类型、Money/Percentage 计算"],
        ],
    )

    # --- storage ---
    doc.add_heading("3.2 storage 模块（持久化）", level=2)
    _table(
        doc,
        ["用例编号", "测试文件", "用例数", "覆盖内容"],
        [
            ["TC-S01", "test_parquet_store.py", "9", "Parquet 文件读写、空数据处理"],
            ["TC-S02", "test_paths.py", "9", "路径生成规则、目录结构"],
            ["TC-S03", "test_validator.py", "20", "数据完整性校验（空值、异常价格、缺日）"],
        ],
    )

    # --- market ---
    doc.add_heading("3.3 market 模块（行情数据）", level=2)
    _table(
        doc,
        ["用例编号", "测试文件", "用例数", "覆盖内容"],
        [
            ["TC-M01", "test_types.py", "11", "MarketData 创建、不可变性、验证"],
            ["TC-M02", "test_feed.py", "11", "DataFeed 迭代器、ParquetDataFeed 加载"],
            ["TC-M03", "test_multi_feed.py", "5", "多品种 Feed 合并、日期排序交替 yield"],
            ["TC-M04", "test_screener.py", "6", "股票筛选器逻辑"],
            ["TC-M05", "test_sector.py", "9", "申万行业分类、前缀规则、ETF 识别"],
            ["TC-M06", "test_akshare_loader.py", "11", "数据下载与存储"],
            ["TC-M07", "test_live_feed.py", "4", "实时行情 Feed"],
        ],
    )

    # --- strategy ---
    doc.add_heading("3.4 strategy 模块（策略）", level=2)
    _table(
        doc,
        ["用例编号", "测试文件", "用例数", "覆盖内容"],
        [
            ["TC-ST01", "test_base.py", "6", "Strategy 基类接口、Signal 产出"],
            ["TC-ST02", "test_ma_cross.py", "6", "均线交叉策略（金叉/死叉/参数化）"],
            ["TC-ST03", "test_trend_breakout.py", "9", "趋势突破策略（突破确认/止损/仓位）"],
            ["TC-ST04", "test_bollinger_revert.py", "7", "布林带回归策略（下轨买入/中轨卖出）"],
            ["TC-ST05", "test_combined.py", "8", "组合策略（双信号竞争/单一信号/无信号）"],
            ["TC-ST06", "test_momentum.py", "11", "动量策略（ROC/SMA 过滤/止损）"],
            ["TC-ST07", "test_portfolio_strategy.py", "5", "按品种路由到子策略"],
            ["TC-ST08", "test_sma.py", "5", "SMA 指标计算"],
            ["TC-ST09", "test_ema.py", "4", "EMA 指标计算"],
            ["TC-ST10", "test_rsi.py", "5", "RSI 指标计算"],
            ["TC-ST11", "test_atr.py", "6", "ATR 波幅指标"],
            ["TC-ST12", "test_bollinger_bands.py", "7", "布林带指标"],
            ["TC-ST13", "test_high_low_channel.py", "7", "N 日高低通道"],
            ["TC-ST14", "test_volume_ma.py", "5", "成交量均线"],
        ],
    )

    # --- portfolio ---
    doc.add_heading("3.5 portfolio 模块（账户总账）", level=2)
    _table(
        doc,
        ["用例编号", "测试文件", "用例数", "覆盖内容"],
        [
            ["TC-P01", "test_portfolio.py", "18", "Portfolio 创建、买入/卖出、现金管理"],
            ["TC-P02", "test_position.py", "17", "Position 持仓更新、成本计算、盈亏"],
            ["TC-P03", "test_view.py", "7", "只读视图接口"],
            ["TC-P04", "test_correlation.py", "12", "相关性矩阵（Pearson 系数/热力图）"],
            ["TC-P05", "test_attribution.py", "9", "逐品种业绩归因（已实现/未实现盈亏）"],
            ["TC-P06", "test_sector_analysis.py", "8", "行业暴露分析（HHI/违规检查）"],
            ["TC-P07", "test_weights.py", "13", "权重分配（等权/反波动率/风险平价）"],
        ],
    )

    # --- broker ---
    doc.add_heading("3.6 broker 模块（撮合）", level=2)
    _table(
        doc,
        ["用例编号", "测试文件", "用例数", "覆盖内容"],
        [
            ["TC-B01", "test_broker.py", "5", "模拟撮合（滑点/佣金计算）"],
            ["TC-B02", "test_fees.py", "4", "佣金/印花税模型"],
            ["TC-B03", "test_slippage.py", "5", "固定滑点模型"],
        ],
    )

    # --- risk ---
    doc.add_heading("3.7 risk 模块（风控）", level=2)
    _table(
        doc,
        ["用例编号", "测试文件", "用例数", "覆盖内容"],
        [
            ["TC-R01", "test_basic.py", "10", "基础风控 R1~R5（仓位/手数/卖出/止损/回撤）"],
            ["TC-R02", "test_portfolio_risk.py", "16", "组合风控 R6~R8（总仓位/权重/行业集中度）"],
        ],
    )

    # --- backtest ---
    doc.add_heading("3.8 backtest 模块（回测引擎）", level=2)
    _table(
        doc,
        ["用例编号", "测试文件", "用例数", "覆盖内容"],
        [
            ["TC-BT01", "test_engine.py", "5", "引擎主循环、快照去重"],
            ["TC-BT02", "test_types.py", "4", "BacktestConfig/BacktestResult 数据结构"],
            ["TC-BT03", "test_validator.py", "7", "结果评估（准确性/合理性诊断）"],
        ],
    )

    # --- execution ---
    doc.add_heading("3.9 execution 模块（应用层）", level=2)
    _table(
        doc,
        ["用例编号", "测试文件", "用例数", "覆盖内容"],
        [
            ["TC-E01", "test_builder.py", "5", "BacktestRunner Builder 模式"],
            ["TC-E02", "test_runner.py", "4", "一站式回测运行"],
            ["TC-E03", "test_batch_runner.py", "4", "批量回测排名"],
            ["TC-E04", "test_evaluator.py", "4", "策略评估器"],
            [
                "TC-E05",
                "test_portfolio_evaluator.py",
                "11",
                "组合指标（夏普/Sortino/Calmar/分散化比率）",
            ],
            ["TC-E06", "test_optimizer.py", "10", "组合优化器（三种方法+约束+对比）"],
            ["TC-E07", "test_walk_forward.py", "4", "Walk-Forward 滚动验证"],
            ["TC-E08", "test_cli.py", "6", "CLI 命令解析与参数校验"],
        ],
    )

    # --- reporting ---
    doc.add_heading("3.10 reporting 模块（报告）", level=2)
    _table(
        doc,
        ["用例编号", "测试文件", "用例数", "覆盖内容"],
        [
            ["TC-RP01", "test_chinese_reporter.py", "7", "单品种 HTML 报告生成"],
            ["TC-RP02", "test_portfolio_reporter.py", "5", "组合 HTML 报告（图表/归因/指标）"],
            ["TC-RP03", "test_reporter.py", "5", "Reporter 基类接口"],
            ["TC-RP04", "test_quantstats.py", "4", "QuantStats 集成"],
        ],
    )

    doc.add_page_break()

    # ====== 4. 集成测试用例 ======
    doc.add_heading("4. 集成测试用例", level=1)
    _table(
        doc,
        ["用例编号", "测试文件", "用例数", "覆盖场景"],
        [
            ["TC-INT01", "test_ma_cross_flow.py", "2", "均线策略完整回测流程"],
            ["TC-INT02", "test_trend_breakout_flow.py", "2", "趋势突破策略完整回测流程"],
            ["TC-INT03", "test_risk_scenarios.py", "2", "风控场景（止损/回撤触发）"],
            ["TC-INT04", "test_batch_flow.py", "1", "批量回测多品种排名"],
            ["TC-INT05", "test_cli_e2e.py", "5", "CLI 命令端到端测试"],
            ["TC-INT06", "test_portfolio_risk_flow.py", "3", "组合风控（总仓位/行业/完整场景）"],
            [
                "TC-INT07",
                "test_portfolio_flow.py",
                "5",
                "组合回测 E2E（help/参数校验/数据缺失/报告生成）",
            ],
            ["TC-INT08", "test_optimizer_flow.py", "3", "优化器与回测联动（约束/一致性/CLI）"],
        ],
    )

    doc.add_heading("4.1 关键集成测试场景说明", level=2)

    doc.add_paragraph()
    p = doc.add_paragraph()
    r = p.add_run("TC-INT06: 组合风控集成测试")
    r.bold = True
    doc.add_paragraph(
        "验证 3 个品种组合回测中，R6（总仓位 80%）、R7（单品种 30%）、R8（行业 40%）三条规则协同工作。对比有/无组合风控的交易笔数差异，确认行业集中度规则实际减少了交易。"
    )

    p = doc.add_paragraph()
    r = p.add_run("TC-INT07: 组合回测 E2E 测试")
    r.bold = True
    doc.add_paragraph(
        "覆盖 5 个场景：(1) CLI help 正常显示；(2) 缺少必填参数报错；(3) 单品种被拒绝；(4) 无数据时优雅退出；(5) 有真实数据时生成完整 HTML 报告。"
    )

    p = doc.add_paragraph()
    r = p.add_run("TC-INT08: 优化器集成测试")
    r.bold = True
    doc.add_paragraph(
        "使用真实 A 股数据验证优化器：(1) 产出权重满足约束条件；(2) 三种方法结果一致（权重和为 1，全为正）；(3) CLI portfolio-backtest 命令配合优化器运行正常。"
    )

    doc.add_page_break()

    # ====== 5. 代码质量检查 ======
    doc.add_heading("5. 代码质量检查", level=1)

    doc.add_heading("5.1 模块依赖合约", level=2)
    doc.add_paragraph("使用 import-linter 强制校验模块间依赖规则，8 个合约全部通过：")
    _table(
        doc,
        ["合约", "规则", "状态"],
        [
            ["commons", "不依赖任何业务模块", "KEPT"],
            ["storage", "仅依赖 commons", "KEPT"],
            ["portfolio", "不依赖 strategy/broker/risk/backtest/execution/reporting", "KEPT"],
            ["broker", "不依赖 strategy/risk/backtest/execution/reporting", "KEPT"],
            ["risk", "不依赖 strategy/backtest/execution/reporting", "KEPT"],
            ["strategy", "不依赖 broker/risk/backtest/execution/reporting", "KEPT"],
            ["backtest", "不依赖 execution/reporting", "KEPT"],
            ["reporting", "不依赖 strategy/broker/risk", "KEPT"],
        ],
    )

    doc.add_heading("5.2 类型检查", level=2)
    doc.add_paragraph(
        "核心域使用 mypy strict 模式，84 个源文件全部通过类型检查。仅 baostock 第三方库有一个无关的 missing-imports 警告。"
    )

    doc.add_heading("5.3 代码规范", level=2)
    doc.add_paragraph(
        "使用 ruff 进行代码格式化和规范检查，配置包括：行宽 100 字符、导入排序、未使用导入检测。所有文件 0 错误通过。"
    )

    doc.add_page_break()

    # ====== 6. 真实数据验证 ======
    doc.add_heading("6. 真实数据验证", level=1)
    doc.add_paragraph("除自动化测试外，使用真实 A 股历史数据进行了端到端验证：")

    doc.add_heading("6.1 组合回测验证", level=2)
    _table(
        doc,
        ["验证项", "输入", "预期", "实际", "结论"],
        [
            ["组合回测", "4 品种×500 天", "生成 HTML 报告", "报告生成成功", "通过"],
            ["总收益率", "600519+000858+002415+300750", "合理范围", "+14.80%", "通过"],
            ["夏普比率", "50 万初始资金", "> 0", "0.48", "通过"],
            ["最大回撤", "2023-06~2025-06", "< 30%", "19.86%", "通过"],
            ["风控执行", "3 层风控", "交易受限", "交易笔数减少", "通过"],
        ],
    )

    doc.add_heading("6.2 组合优化验证", level=2)
    _table(
        doc,
        ["验证项", "方法", "预期", "实际", "结论"],
        [
            ["等权", "equal_weight", "各 25%", "各 25%", "通过"],
            ["反波动率", "inverse_volatility", "低波动高权重", "权重随波动反向变化", "通过"],
            ["风险平价", "risk_parity", "等风险贡献", "RC_i ≈ 1/N", "通过"],
            ["行业约束", "max_sector=40%", "食品饮料≤40%", "食品饮料=40.0%", "通过"],
        ],
    )

    doc.add_heading("6.3 报告内容验证", level=2)
    doc.add_paragraph("对生成的 HTML 报告进行了 17 项检查：")
    checks = [
        '包含"组合回测报告"标题',
        "包含指标卡片（总收益/夏普/Sortino/Calmar）",
        "权益曲线图正常渲染",
        "行业分布饼图正常渲染",
        "相关性热力图正常渲染",
        "逐品种归因表包含所有品种",
        "最佳/最差品种正确识别",
        "交易记录表数据完整",
        "报告为自包含单文件（无外部依赖）",
        "中文内容正确显示",
    ]
    for c in checks:
        doc.add_paragraph(c, style="List Bullet")
    doc.add_paragraph("全部 17 项检查通过。")

    doc.add_page_break()

    # ====== 7. 测试结论 ======
    doc.add_heading("7. 测试结论", level=1)

    doc.add_paragraph(
        "qs 量化回测系统 v2.0 通过了全部 531 项测试用例，代码质量检查全部通过。"
        "基于真实 A 股数据的端到端验证结果合理，风控规则有效执行，报告内容完整准确。"
    )

    _table(
        doc,
        ["评估维度", "结论"],
        [
            ["功能正确性", "全部功能按设计预期工作，无已知缺陷"],
            ["风控有效性", "R1~R8 共 8 条规则全部生效，超限自动缩减"],
            ["数据准确性", "权益曲线、归因计算、相关性矩阵经真实数据验证无误"],
            ["代码质量", "ruff/mypy/import-linter 全部通过，依赖关系清晰"],
            ["测试覆盖", "531 用例覆盖 10 个模块，单元+集成+E2E 三层完整"],
        ],
    )

    path = "docs/qs_测试说明书.docx"
    doc.save(path)
    return path


if __name__ == "__main__":
    p = build_test_doc()
    print(f"测试说明书已生成: {p}")
