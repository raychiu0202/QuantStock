"""生成用户使用手册 Word 文档。

运行: uv run python docs/generate_manual.py
"""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

SCREENSHOTS_DIR = Path("docs/screenshots")

doc = Document()

# 样式设置
style = doc.styles["Normal"]
style.font.name = "微软雅黑"
style.font.size = Pt(11)
style.paragraph_format.space_after = Pt(6)

# 标题样式
for level in range(1, 4):
    h = doc.styles[f"Heading {level}"]
    h.font.name = "微软雅黑"
    h.font.color.rgb = RGBColor(0x1A, 0x56, 0xDB)


def add_title(text: str) -> None:
    doc.add_heading(text, level=0)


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


def add_numbered(text: str) -> None:
    doc.add_paragraph(text, style="List Number")


def add_table(headers: list[str], rows: list[list[str]]) -> None:
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Light Grid Accent 1"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    # 表头
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = h
        for p in cell.paragraphs:
            for run in p.runs:
                run.bold = True
    # 数据行
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            table.rows[ri + 1].cells[ci].text = val


def add_screenshot(filename: str, width: float = 6.0) -> None:
    """插入截图到文档。如果文件不存在则显示占位符。"""
    path = SCREENSHOTS_DIR / filename
    if path.exists():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run()
        run.add_picture(str(path), width=Inches(width))
        doc.add_paragraph()  # 图片后留白
    else:
        p = doc.add_paragraph()
        run = p.add_run(f"【截图缺失：{filename}】")
        run.font.color.rgb = RGBColor(0x9C, 0xA3, 0xAF)
        run.italic = True
        doc.add_paragraph()


# ========================================================================
# 正文开始
# ========================================================================

LQ = "\u201c"  # "
RQ = "\u201d"  # "

add_title("qs 用户使用手册")
doc.add_paragraph("版本：v2.0").runs[0].font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
doc.add_paragraph("更新日期：2026-06-05").runs[0].font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
doc.add_page_break()

# ---- 第一章 ----
add_h1("一、量化交易是什么？")

add_h2("1.1 用一句话说")
add_para("量化交易 = 用数据和规则来决定买卖，而不是凭感觉。")
add_para(
    f"普通股民买股票靠{LQ}感觉这个要涨{RQ}。量化交易员不一样，他把{LQ}什么时候买、什么时候卖{RQ}"
    f"写成明确的规则，用历史数据验证这些规则到底能不能赚钱。"
)

add_h2("1.2 本系统做什么")
add_para("本系统（qs）帮你做三件事：")
add_numbered("下载历史数据 — A 股过去每天的股价、成交量")
add_numbered(f"回测 — 用历史数据{LQ}假装{RQ}按规则交易，看过去几年能赚多少钱")
add_numbered("ML 选股 — 用机器学习从几百只股票里挑出最有潜力的 Top-10")
add_para("整个过程不涉及真金白银，纯粹是研究工具。")

# ---- 第二章 ----
doc.add_page_break()
add_h1("二、核心概念")

add_para("（看不懂可以跳过，用到再回来查）", bold=False)

add_h2("2.1 回测")
add_para(
    f"拿过去的行情数据{LQ}假装{RQ}交易一遍。比如{LQ}如果我从 2020 年开始，每次 5 日均线上穿 "
    f"20 日均线就买，到现在能赚多少？{RQ}"
)
add_para(
    f"回测结果告诉你的不是{LQ}未来能赚多少{RQ}，而是{LQ}这个规则在过去表现如何{RQ}。"
    f"过去好的未来不一定好，但过去就亏的，未来基本也不会好。"
)

add_h2("2.2 因子")
add_para(
    f"一个{LQ}打分指标{RQ}。比如{LQ}过去 20 天涨了多少{RQ}是一个因子，"
    f"{LQ}成交量是否放大{RQ}是另一个因子。"
    f"因子有价值，是因为它和未来收益有相关性。"
)
add_para("本系统内置了 14 个因子：")

add_table(
    ["类别", "因子", "白话解释"],
    [
        ["动量", "20日/60日/120日动量", "过去一段时间涨了多少"],
        ["动量", "5日反转", "短期跌太多的可能反弹"],
        ["波动", "历史波动率", "股价波动的剧烈程度"],
        ["波动", "ATR比率", "真实波幅占价格的比例"],
        ["量价", "量比", "成交量比平时大多少"],
        ["量价", "换手率代理", "交易活跃程度"],
        ["量价", "量价背离", "放量但不涨，可能见顶"],
        ["技术", "RSI", "涨太多还是跌太多（0~100）"],
        ["技术", "布林带位置", "当前价格在波动通道的什么位置"],
        ["技术", "ROC", "价格变化的速度"],
        ["基本面代理", "流动性", "交易是否容易"],
        ["基本面代理", "价格水平", "绝对价格高还是低"],
    ],
)

add_h2("2.3 因子分析指标")
add_bullet("IC（信息系数）：因子值和未来收益的相关性。绝对值越大越好，> 0.03 算有效")
add_bullet("IR（信息比率）：IC 的稳定性。越高说明预测力越持续稳定")
add_bullet("胜率：IC 为正的比例。> 50% 说明因子多数时候有效")
add_bullet("评级：A=优秀 B=良好 C=一般 D=无效")

add_h2("2.4 ML 选股")
add_para(
    f"不是用一条规则选股，而是让机器学习模型同时看 14 个因子，自动学会"
    f"{LQ}什么样的股票组合会涨{RQ}。模型给每只股票打分，分数越高越看好。"
)

add_h2("2.5 轮动回测")
add_para(
    f"定期（比如每 20 个交易日）重新用 ML 模型给所有股票打分，卖掉跌出前 10 的，"
    f"买入新进前 10 的。模拟{LQ}定期调仓{RQ}的投资方式。"
)

add_h2("2.6 Walk-forward（滚动训练）")
add_para(
    f"确保回测时不用{LQ}未来信息{RQ}。每次选股只用当时已有的数据重新训练模型。"
    f"Walk-forward 模式下的结果更真实，但收益率通常更低。推荐使用。"
)

add_h2("2.7 关键指标解读")
add_table(
    ["指标", "含义", "多少算好"],
    [
        ["总收益率", "从头到尾赚了多少", "> 0 就行，> 50% 不错"],
        ["年化收益", "平均每年赚多少", "> 8% 就跑赢大多数散户"],
        ["最大回撤", "从最高点跌下来最多多少", "< 20% 可接受"],
        ["夏普比率", "每承担 1 份风险换多少收益", "> 1 不错，> 2 很好"],
        ["评级", "综合打分", "A/B 可考虑实战，C/D 别用"],
    ],
)

# ---- 第三章 ----
doc.add_page_break()
add_h1("三、使用流程")

add_para("推荐路线（从零开始）：")
add_numbered("数据管理 \u2192 下载单股数据（试一只股票，如 600519 贵州茅台）")
add_numbered("数据管理 \u2192 计算因子")
add_numbered("首页 \u2192 回测（看看策略在这只股票上表现如何）")
add_numbered("因子 \u2192 分析（看看哪些因子有效）")
add_numbered("数据管理 \u2192 批量下载沪深300（准备做 ML 选股）")
add_numbered("轮动回测 \u2192 训练模型 \u2192 查看 Top-10 推荐")
add_numbered("轮动回测 \u2192 运行回测（Walk-forward 模式）\u2192 查看业绩指标")

# ---- 第四章 ----
doc.add_page_break()
add_h1("四、页面功能详解")

add_screenshot("home.png")

add_h2("4.1 首页 \u2014 单股回测")
add_para("功能：对单只股票运行策略回测。")
add_para("操作步骤：")
add_numbered("选择一个标的（如下载数据后会出现列表）")
add_numbered("选择策略（双均线交叉/趋势突破/布林回归等）")
add_numbered("设置日期范围")
add_numbered(f"点击{LQ}运行{RQ}")
add_numbered("查看结果")
add_para("结果怎么看：")
add_bullet("先看评级：A/B 说明策略有效，C/D 说明不适合")
add_bullet("看最大回撤：> 30% 说明风险大")
add_bullet("看权益曲线：稳步上升好，大起大落不好")
add_bullet("交易笔数太多（>500）说明频繁买卖，手续费吃利润")

add_screenshot("home.png")  # 回测结果需运行后截取，暂用首页截图

doc.add_page_break()

add_h2("4.2 数据管理")
add_para("功能：下载和管理所有数据。这是系统的入口\u2014\u2014没有数据，其他功能都用不了。")

add_screenshot("data.png")

add_h3("下载单股数据")
add_numbered(f"点击{LQ}下载单股数据{RQ}")
add_numbered("输入股票代码（如 600519=贵州茅台、000858=五粮液、510300=沪深300ETF）")
add_numbered("设置日期范围（建议 2020-01-01 到 2025-12-31）")
add_numbered("点击下载")
add_para(f"怎么查股票代码？打开任意炒股软件或百度{LQ}XX股票代码{RQ}。")

add_screenshot("data_download.png")

add_h3("批量下载")
add_numbered(f"点击{LQ}批量下载{RQ}")
add_numbered("选择股票池：沪深300（大盘蓝筹）或中证500（中盘成长）")
add_numbered("设置日期范围")
add_numbered("点击下载（约 3~5 分钟，300 只股票）")

add_screenshot("data_batch.png")

add_h3("计算因子")
add_para("数据下载完成后，才能计算因子：")
add_numbered(f"点击{LQ}计算因子{RQ}")
add_numbered("选择一只已有数据的标的")
add_numbered("点击计算（系统会计算 14 个因子）")
add_numbered(f"完成后可到{LQ}因子{RQ}页面查看分析结果")

add_screenshot("data_factors.png")

doc.add_page_break()

add_h2("4.3 因子分析")

add_screenshot("factor.png")

add_para("功能：分析每个因子对收益的预测能力。")
add_para("前提：目标标的已经计算了因子。")
add_para("操作步骤：")
add_numbered("选择一个有因子数据的标的")
add_numbered(f"点击{LQ}分析{RQ}")
add_numbered("查看因子评级表")

add_para("结果解读：")
add_table(
    ["列", "含义"],
    [
        ["因子名称", "中文描述 + 英文代码"],
        ["IC均值", "预测力强度，绝对值越大越好（> 0.03 算有效）"],
        ["IR", "预测力稳定性，越高越好（> 0.5 算不错）"],
        ["胜率", "因子有效天数占比（> 50% 算有效）"],
        ["评级", "综合评价，A最好 D最差"],
    ],
)
add_para(f"点击{LQ}详情{RQ}可以看到该因子的 IC 时序趋势图。IC 线长期在零线上方，说明因子持续有效。")

add_screenshot("factor.png")  # 因子详情需分析后截取，暂用因子页截图

doc.add_page_break()

add_h2("4.4 轮动回测（核心功能）")

add_screenshot("rotation.png")

add_para("功能：从几百只股票中用 ML 选出 Top-N，定期调仓，看整体业绩。这是整个系统最有价值的功能。")
add_para("前提：目标股票池已经批量下载了数据并且已经批量计算了因子。")

add_h3("第一步：训练模型")
add_numbered("选择股票池（沪深300 或 中证500）")
add_numbered("选择模型类型（LightGBM 或 XGBoost，默认 LightGBM 即可）")
add_numbered(f"点击{LQ}训练模型{RQ}")
add_numbered("等待 10~30 秒")

add_para("训练结果看什么：")
add_bullet("R\u00b2 得分：模型预测能力。0.1~0.3 算正常（金融数据噪声大）")
add_bullet("Top-10 推荐：模型当前最看好的 10 只股票及其得分")
add_bullet("特征重要性：哪些因子对模型决策最有用")

add_screenshot("rotation.png")  # 训练结果需运行后截取，暂用轮动页截图

add_h3("第二步：运行回测")
add_numbered("设置日期范围（建议至少 1 年）")
add_numbered("持仓数量：选 10（Top-10 等权）")
add_numbered("再平衡天数：20（约一个月调仓一次）")
add_numbered("Walk-forward 模式：建议开启（结果更真实）")
add_numbered(f"点击{LQ}运行回测{RQ}")
add_numbered("等待 1~5 分钟（Walk-forward 模式较慢）")

add_para("回测结果看什么：")
add_bullet("评级：A/B 说明策略可行")
add_bullet("总收益率：整个区间赚了多少")
add_bullet("最大回撤：最多亏过多少（做好心理准备）")
add_bullet("夏普比率：风险调整后的收益")
add_bullet("权益曲线：整体向上好，平稳向上更好")

add_para("注意：Walk-forward 模式下的收益率通常比预训练模式低很多，但更接近真实。")

add_screenshot("rotation.png")  # 回测结果需运行后截取，暂用轮动页截图

doc.add_page_break()

add_h2("4.5 对比")
add_para("功能：同一只股票上对比不同策略的表现。选择标的和日期范围，系统同时运行多个策略并排展示。")

add_h2("4.6 行情")
add_para("功能：查看股票最新行情（开盘/最高/最低/收盘/成交量）。")

add_h2("4.7 ML 选股")
add_para(f"功能：用机器学习模型给单只股票打分。适合研究单只股票。多股选股请用{LQ}轮动回测{RQ}。")

# ---- 第五章 ----
doc.add_page_break()
add_h1("五、常见问题")

add_h3("Q：下载失败怎么办？")
add_para("通常是网络问题，稍后重试。如果批量下载中个别失败，不影响整体。")

add_h3("Q：因子评级都是 D 怎么办？")
add_para(
    "正常。大部分因子在单只股票上的预测力有限。做 ML 多股选股时，"
    "因子效果会更好，因为模型能综合多个因子的信息。"
)

add_h3("Q：轮动回测收益率为负？")
add_para(
    "正常。量化策略不是稳赚的。换一个日期范围、换一个股票池、调整持仓数量，"
    "可能得到不同结果。核心是理解策略的逻辑，而不是追求某个好看的数字。"
)

add_h3("Q：Walk-forward 和预训练结果差很多？")
add_para(
    "Walk-forward 更真实。预训练模式用未来数据训练模型，结果虚高。"
    "做决策时以 Walk-forward 结果为准。"
)

add_h3("Q：如何查找股票代码？")
add_para("打开任意炒股软件（同花顺/东方财富/大智慧），搜索股票名称即可看到代码。常见代码：")
add_bullet("600519 = 贵州茅台")
add_bullet("000858 = 五粮液")
add_bullet("510300 = 沪深300ETF")
add_bullet("600036 = 招商银行")

# ---- 保存 ----
doc.save("docs/qs_用户使用手册_v2.docx")
print("已生成: docs/qs_用户使用手册_v2.docx")
