"""生成最终项目报告 DOCX（概述 / 用户手册 / 总结）。

运行：
    python "04-软件交付/代码/make_project_report.py"
输出：
    仓库根目录 项目报告.docx
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / "04-软件交付" / "screenshots"
OUT = ROOT / "项目报告.docx"

REPO = "https://github.com/Samambaia222/nanning-bird-map"
AUTHOR = "董沐瑶"
STUDENT_ID = "2415070140"
CLASS_NAME = "24 计本班"
COURSE = "机器学习项目实战"

BODY_FONT = "宋体"
HEAD_FONT = "黑体"
LATIN_FONT = "Times New Roman"


# --------------------------------------------------------------------- 基础排版
def set_run_font(run, name=BODY_FONT, size=12, bold=False, color=None):
    run.font.name = LATIN_FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), name)
    rfonts.set(qn("w:ascii"), LATIN_FONT)
    rfonts.set(qn("w:hAnsi"), LATIN_FONT)
    if color is not None:
        run.font.color.rgb = RGBColor(*color)


def setup_document(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(3.0)

    normal = doc.styles["Normal"]
    normal.font.name = LATIN_FONT
    normal.font.size = Pt(12)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(0)

    for level, size in ((1, 16), (2, 14), (3, 12)):
        style = doc.styles[f"Heading {level}"]
        style.font.name = LATIN_FONT
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.element.rPr.rFonts.set(qn("w:eastAsia"), HEAD_FONT)
        style.paragraph_format.space_before = Pt(12 if level == 1 else 8)
        style.paragraph_format.space_after = Pt(6)


def add_page_number_footer(doc: Document) -> None:
    paragraph = doc.sections[0].footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("第 ")
    set_run_font(run, size=10)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run2 = paragraph.add_run()
    run2._element.append(fld_begin)
    run2._element.append(instr)
    run2._element.append(fld_end)
    set_run_font(run2, size=10)
    run3 = paragraph.add_run(" 页")
    set_run_font(run3, size=10)


def heading(doc: Document, text: str, level: int = 1) -> None:
    para = doc.add_heading(level=level)
    run = para.add_run(text)
    set_run_font(run, name=HEAD_FONT, size={1: 16, 2: 14, 3: 12}[level], bold=True)


def body(doc: Document, text: str, indent: bool = True, space_after: int = 4) -> None:
    para = doc.add_paragraph()
    para.paragraph_format.line_spacing = 1.5
    para.paragraph_format.space_after = Pt(space_after)
    if indent:
        para.paragraph_format.first_line_indent = Pt(24)
    run = para.add_run(text)
    set_run_font(run)


def bullet(doc: Document, text: str) -> None:
    para = doc.add_paragraph()
    para.paragraph_format.line_spacing = 1.5
    para.paragraph_format.left_indent = Pt(24)
    para.paragraph_format.space_after = Pt(2)
    run = para.add_run("• " + text)
    set_run_font(run)


def caption(doc: Document, text: str) -> None:
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_before = Pt(2)
    para.paragraph_format.space_after = Pt(8)
    run = para.add_run(text)
    set_run_font(run, size=10.5, color=(70, 70, 70))


def picture(doc: Document, path: Path, width_cm: float, text: str) -> None:
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_before = Pt(6)
    para.paragraph_format.space_after = Pt(0)
    para.add_run().add_picture(str(path), width=Cm(width_cm))
    caption(doc, text)


def shade(cell, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def table(doc: Document, header: list[str], rows: list[list[str]], widths=None, font_size=10.5) -> None:
    tbl = doc.add_table(rows=1, cols=len(header))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    header_row = tbl.rows[0]
    tr_pr = header_row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)
    for index, text in enumerate(header):
        cell = tbl.rows[0].cells[index]
        cell.text = ""
        para = cell.paragraphs[0]
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_after = Pt(2)
        run = para.add_run(text)
        set_run_font(run, name=HEAD_FONT, size=font_size, bold=True)
        shade(cell, "E8EEF4")
    for row in rows:
        new_row = tbl.add_row()
        row_pr = new_row._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        row_pr.append(cant_split)
        cells = new_row.cells
        for index, text in enumerate(row):
            cells[index].text = ""
            para = cells[index].paragraphs[0]
            para.paragraph_format.space_after = Pt(2)
            para.paragraph_format.line_spacing = 1.15
            run = para.add_run(str(text))
            set_run_font(run, size=font_size)
    if widths:
        for index, width in enumerate(widths):
            tbl.columns[index].width = Cm(width)
        for row in tbl.rows:
            for index, width in enumerate(widths):
                row.cells[index].width = Cm(width)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def page_break(doc: Document) -> None:
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ------------------------------------------------------------------------- 封面
def build_cover(doc: Document) -> None:
    for _ in range(3):
        doc.add_paragraph()
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run("南宁城市观鸟地图")
    set_run_font(run, name=HEAD_FONT, size=28, bold=True)

    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run("——基于 eBird 清单的城市鸟类出现风险桌面应用")
    set_run_font(run, name=HEAD_FONT, size=14)

    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run("项目报告")
    set_run_font(run, name=HEAD_FONT, size=18, bold=True)

    for _ in range(4):
        doc.add_paragraph()

    info = [
        ("姓　　名", AUTHOR),
        ("学　　号", STUDENT_ID),
        ("专业/班级", CLASS_NAME),
        ("课程名称", COURSE),
        ("代码仓库", REPO),
        ("软件版本", "南宁城市观鸟地图 1.0.0（Win64）"),
        ("日　　期", "2026 年 12 月"),
    ]
    tbl = doc.add_table(rows=0, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for label, value in info:
        cells = tbl.add_row().cells
        cells[0].width = Cm(4.2)
        cells[1].width = Cm(10.5)
        para = cells[0].paragraphs[0]
        para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        run = para.add_run(label + "：")
        set_run_font(run, size=12, bold=True)
        para = cells[1].paragraphs[0]
        run = para.add_run(value)
        set_run_font(run, size=12)

    page_break(doc)


# --------------------------------------------------------------------- 一、概述
def build_overview(doc: Document) -> None:
    heading(doc, "一、项目概述")

    heading(doc, "1.1 目标用户", 2)
    body(
        doc,
        "软件的目标用户是南宁市的普通观鸟爱好者、自然教育从业者，以及需要安排户外活动的城市居民。"
        "这些人熟悉“什么时候去哪里能看到什么鸟”这类问题，但通常没有时间翻查多年观鸟记录，"
        "也很难判断某次出行到底值不值得。",
    )
    body(
        doc,
        "第二类用户是课程与科普场景中的讲解者：他们需要在一个不联网、不用配置环境的程序里，"
        "现场演示“日期、位置、天气如何影响鸟类出现风险”，因此软件必须能离线运行、"
        "输入门槛低、结果解释清楚。",
    )

    heading(doc, "1.2 应用场景", 2)
    bullet(doc, "周末出行前：输入计划前往的公园坐标与当天天气，查看三个目标物种的风险等级，决定是否换地点或换时间。")
    bullet(doc, "自然教育活动：教师提前批量导入一组候选日期和地点，用表格结果挑出风险较高、适合带队观察的时间段。")
    bullet(doc, "长期观察计划：用“月度风险曲线”看同一地点全年 12 个月的概率变化，选定最佳观察月份。")
    bullet(doc, "课程演示：在“模型说明”页展示三个模型的测试指标、判定阈值和适用边界，说明模型能力与局限。")

    heading(doc, "1.3 拟解决的实际问题", 2)
    body(
        doc,
        "第一个问题是“记录多不等于鸟多”。eBird 与 iNaturalist 的数据量取决于去的人有多少，"
        "热门公园的记录自然更多。项目用清单级建模，并区分“只用环境时空特征的地图模型”和"
        "“加入观测努力特征的调查条件模型”，避免把观察强度当成生境质量。",
    )
    body(
        doc,
        "第二个问题是“预测要能用”。观鸟者在出发前能拿到的只有日期、地点和天气，"
        "拿不到“这次能看到多少种鸟”。因此交付给用户的模型只使用 13 个出发前可获得的特征，"
        "保证输入是用户填得出来的。",
    )
    body(
        doc,
        "第三个问题是“结果要说清楚”。模型输出的概率是“本次清单记录到该物种”的估计，"
        "受观察时长与漏记影响，并不等于真实占据概率。软件在界面、图表和说明页里反复标注这一点，"
        "并给出风险等级与首选物种，避免用户把概率当成“一定有/一定没有”。",
    )

    heading(doc, "1.4 开题设计的落实情况", 2)
    body(doc, "对照开题报告，原定设计的落实情况如下表。", indent=True)
    table(
        doc,
        ["原定设计", "落实情况", "说明"],
        [
            ["研究区与目标物种", "已完成", "南宁市，红耳鹎、池鹭、白鹡鸰，与开题一致"],
            ["eBird / iNaturalist / Open-Meteo 采集", "已完成", "8 327 条 occurrence、890 条 iNaturalist、5 844 天天气"],
            ["清单级 0/1 标签重构", "已完成", "758 次清单清洗为 582 条建模样本"],
            ["Logistic / 随机森林 / LightGBM 比较", "已调整", "改为逻辑回归、随机森林、极端随机树、直方图梯度提升、K 近邻 5 种，并加 2 种非机器学习参照"],
            ["时间外推评估", "已完成", "训练 ≤2023、验证 2024、测试 2025，测试集只用一次"],
            ["空间外推（按网格留出）", "部分完成", "用 6 套候选数据集做空间不均衡敏感性分析，未单独做空间留出评估"],
            ["OSM 生境特征", "未实现", "见 1.5 节说明"],
            ["Web 观鸟地图（Streamlit）", "已调整", "指南四要求 Windows 桌面应用，改为 Dear PyGui 桌面程序并打包安装程序"],
            ["Top-5 公园推荐", "已调整", "改为三物种概率、风险等级、首选物种与最佳观察月份"],
        ],
        widths=[4.4, 2.4, 8.2],
    )

    heading(doc, "1.5 主要调整、原因与影响", 2)
    body(
        doc,
        "（1）模型清单调整。开题计划比较三种模型，实际比较了五种并加入两种非机器学习参照。"
        "原因是验证集只有 114 条清单，单一模型之间的差距可能来自随机波动，"
        "加入参照方法才能判断“模型是否真的学到了东西”。影响是实验量增加，但结论更可靠："
        "红耳鹎随机森林的 PR-AUC 0.732 明显高于训练集阳性率参照的 0.614。",
    )
    body(
        doc,
        "（2）OSM 生境特征未纳入。开题计划用 1 km 缓冲区聚合公园面积、水域比例、到邕江距离等特征。"
        "实际执行时发现两处困难：一是南宁可用的 OSM 公园边界稀疏，多处观鸟点落在没有面要素的区域；"
        "二是缓冲区特征在 582 条样本上与经纬度高度共线，加入后验证集指标没有稳定提升。"
        "影响是模型的可解释性弱于原计划——现在只能说明“哪个位置风险高”，"
        "不能说明“因为水域面积大所以风险高”。这一点在报告的局限部分写明。",
    )
    body(
        doc,
        "（3）空间外推只做了敏感性分析。原计划按网格留出 20% 做空间外推，"
        "实际改为构造 6 套候选数据集（全量、近年、核心努力、iNat 覆盖、部署版、空间核心），"
        "比较不同空间与努力筛选下的样本结构。原因是可用网格只有 128 个，"
        "按网格留出后每个物种的测试正例过少，指标波动大于模型差异。"
        "影响是空间泛化能力只有间接证据，最终在 README 与报告中标明“不能外推到南宁以外”。",
    )
    body(
        doc,
        "（4）交付形态调整。开题计划交付 Streamlit 网页，指南四要求 Windows 桌面应用并从源码构建安装程序。"
        "软件改为 Dear PyGui 桌面程序，预测逻辑、模型文件和结果解释完全复用第三阶段的产出。"
        "影响是用户不再需要浏览器与服务器，但也不再具备多人同时访问的能力。",
    )
    page_break(doc)


# ------------------------------------------------------------------ 二、用户手册
def build_manual(doc: Document) -> None:
    heading(doc, "二、用户手册")

    heading(doc, "2.1 软件功能一览", 2)
    table(
        doc,
        ["功能", "位置", "说明"],
        [
            ["手动录入并单条预测", "单条预测页", "填写日期、时间、经纬度、天气，输出三个物种概率与风险等级"],
            ["批量 CSV 导入", "批量导入页", "读取本地 CSV，一次预测多条清单，表格展示前 200 行"],
            ["结果导出", "批量导入页", "把概率、等级、首选物种、最高概率导出为 CSV"],
            ["概率柱状图", "单条预测页", "三个物种的预测概率，纵轴 0–1"],
            ["月度风险曲线", "单条预测页", "固定地点与天气，显示 1–12 月概率与判定阈值线"],
            ["批量概率分布直方图", "批量导入页", "最高概率的分布，纵轴为清单数"],
            ["输入校验与提示", "全部页面", "日期、时间、经纬度、温度、降水、湿度、CSV 列缺失逐项提示"],
            ["模型说明", "模型说明页", "测试指标、判定阈值、13 个特征、适用边界"],
            ["打开样例所在文件夹", "模型说明页", "定位安装目录内的样例 CSV"],
        ],
        widths=[4.4, 2.8, 7.8],
    )

    heading(doc, "2.2 安装与首次启动", 2)
    body(doc, "双击安装程序 NanningBirdMap-1.0.0-win64-setup.exe，按向导完成安装：", indent=True)
    bullet(doc, "第 1 页：欢迎页，显示软件名称、版本与用途说明，点击“下一步”。")
    bullet(doc, "第 2 页：选择安装位置，默认 C:\\Program Files\\NanningBirdMap，可点击“浏览”改到其他目录。")
    bullet(doc, "第 3 页：组件页，可勾选“创建桌面快捷方式”；取消勾选则不创建，开始菜单快捷方式始终创建。")
    bullet(doc, "第 4 页：安装进度，程序会复制 BirdMap.exe、app 目录与自带的 Python 运行环境，磁盘占用约 209 MB。")
    bullet(doc, "第 5 页：完成页，可勾选“立即启动南宁城市观鸟地图”和“查看使用说明”。")
    body(
        doc,
        "安装包大小 41.9 MB。安装完成后，安装目录结构如下，样例输入文件位于 "
        "“安装目录\\app\\assets\\sample_input.csv”，也可以在“模型说明”页点击“打开样例所在文件夹”直接定位。",
    )
    table(
        doc,
        ["路径", "内容"],
        [
            ["BirdMap.exe", "启动器，双击即可运行"],
            ["使用说明.txt", "简明使用说明"],
            ["app\\main.py、ui.py、core.py", "应用源码"],
            ["app\\assets\\models\\", "三个地图模型与 model_metadata.json"],
            ["app\\assets\\sample_input.csv", "6 条 2025 年真实清单样例"],
            ["python\\", "自带的 Python 3.14 运行环境与依赖"],
        ],
        widths=[6.2, 8.8],
    )
    body(
        doc,
        "首次启动需要加载 scikit-learn 与模型文件，约 1–3 秒。若 Windows 弹出“未知发布者”提示，"
        "选择“更多信息 → 仍要运行”即可；安装包未做代码签名。",
    )

    heading(doc, "2.3 完整案例：单条预测", 2)
    body(
        doc,
        "下面用样例文件第一条记录走完整个流程。这条记录来自 2025 年 1 月 2 日 09:30 南宁市区的一次真实观鸟清单，"
        "清单共记录 21 种鸟，坐标为 22.7858°N、108.3894°E，天气为最高 24.9℃、最低 10.8℃、无降水、"
        "最大风速 10.4 km/h、平均湿度 58%。",
    )
    body(doc, "操作步骤：", indent=True)
    bullet(doc, "启动软件，默认进入“单条预测”页，输入框已填入上述样例值。")
    bullet(doc, "如需修改，直接编辑日期、时间、经纬度或天气；日期格式 YYYY-MM-DD，时间格式 HH:MM。")
    bullet(doc, "点击“预测风险”。")
    bullet(doc, "右侧三张卡片显示三个物种的概率、风险等级与判定阈值；下方柱状图显示三者对比。")
    bullet(doc, "查看“月度风险曲线”，必要时在右上角下拉框切换物种。")
    bullet(doc, "阅读图表下方的推荐文本，决定出行月份与地点。")
    picture(doc, SHOTS / "single.png", 15.6, "图 1  单条预测页：输入区、结果卡片、概率柱状图与月度风险曲线")

    body(doc, "本次输入与模型输出的对应关系如下：", indent=True)
    table(
        doc,
        ["物种", "预测概率", "判定阈值", "风险等级", "含义"],
        [
            ["红耳鹎", "86.5%", "0.51", "高", "概率超过阈值 0.20 以上，属于模型认为的高风险区间"],
            ["池鹭", "53.7%", "0.38", "中", "高于阈值但未超过 0.20，属于中等风险"],
            ["白鹡鸰", "64.2%", "0.46", "中", "高于阈值，属于中等风险"],
        ],
        widths=[2.4, 2.4, 2.4, 2.4, 5.0],
    )
    body(
        doc,
        "结果解读：三个物种中红耳鹎概率最高，为 86.5%，因此“首选物种”为红耳鹎。"
        "月度曲线显示，在固定该地点与天气的条件下，2 月的模型概率最高（约 91.5%），"
        "推荐文本据此建议优先安排在 2 月、天气稳定的清晨观察。",
    )
    body(
        doc,
        "需要注意，概率 86.5% 的含义是“在这样的日期、位置和天气下，一次完整清单有较大概率记录到红耳鹎”，"
        "而不是“该地点有 86.5% 的个体存在”。柱状图下方的说明文字与模型说明页都强调了这一点。",
    )

    heading(doc, "2.4 完整案例：批量导入", 2)
    body(
        doc,
        "批量导入用于一次评估多条候选清单。样例文件 sample_input.csv 含 6 条 2025 年清单，覆盖 1、3、5、7、10、12 月。",
    )
    body(doc, "操作步骤：", indent=True)
    bullet(doc, "切换到“批量导入”页，路径框默认指向样例文件。")
    bullet(doc, "点击“加载示例”或“浏览 CSV”选择自己的文件。")
    bullet(doc, "点击“开始预测”，状态栏显示“读取成功：6 条清单”。")
    bullet(doc, "左侧表格显示日期、时间、经纬度、三物种概率与等级、首选物种；右侧显示摘要与概率分布直方图。")
    bullet(doc, "点击“导出预测结果 CSV”，把结果保存到本地。")
    picture(doc, SHOTS / "batch.png", 15.6, "图 2  批量导入页：结果表格、摘要与最高概率分布直方图")

    body(doc, "样例文件字段说明：", indent=True)
    table(
        doc,
        ["字段", "含义", "取值范围"],
        [
            ["date", "观察日期", "YYYY-MM-DD"],
            ["time", "观察开始时间", "HH:MM"],
            ["lat / lon", "经纬度（WGS84）", "南宁市约 22.1–23.7 / 107.0–109.7"],
            ["temp_max / temp_min", "日最高温、日最低温（℃）", "-10–50 / -20–45"],
            ["precip", "日降水量（mm）", "0–500"],
            ["wind_max", "日最大风速（km/h）", "0–100"],
            ["humidity_mean", "日平均湿度（%）", "0–100"],
            ["is_rainy", "是否降雨（可省略）", "0 / 1，省略时按 precip > 0 判断"],
        ],
        widths=[4.0, 6.2, 4.8],
    )
    body(
        doc,
        "批量结果的用法：按“红耳鹎”列从高到低排序，可以挑出最可能看到红耳鹎的日期；"
        "对比同一天不同地点的概率，可以判断位置的影响；导出的 CSV 可以直接放进表格软件继续分析。",
    )

    heading(doc, "2.5 输入缺失或格式错误时的提示", 2)
    body(
        doc,
        "程序对每个输入字段单独校验，出错时在按钮下方显示红色提示，说明具体字段与正确格式，"
        "并且不会用旧结果冒充新结果：一旦校验失败，结果卡片与两张图会清空。",
    )
    picture(doc, SHOTS / "error.png", 15.6, "图 3  输入非法时的提示：日期格式错误、经纬度超出研究区范围")
    table(
        doc,
        ["校验项", "规则", "提示示例"],
        [
            ["日期", "YYYY-MM-DD 且为有效日期", "日期格式应为 YYYY-MM-DD，例如 2025-04-12"],
            ["时间", "HH:MM 或 HH:MM:SS", "时间格式应为 HH:MM，例如 07:30"],
            ["纬度", "20–25 之间", "纬度 不能大于 25.0"],
            ["经度", "105–112 之间", "经度 不能大于 112.0"],
            ["温度", "最高 -10–50℃，最低 -20–45℃", "最低温不能高于最高温"],
            ["降水 / 风速 / 湿度", "非负且在合理上限内", "降水 不能小于 0.0"],
            ["CSV 结构", "九列必需，缺列直接报错", "缺少必要列：precip、wind_max"],
            ["CSV 行内容", "逐行校验并报行号", "第 5 行：时间格式应为 HH:MM"],
        ],
        widths=[3.4, 5.2, 6.4],
    )

    heading(doc, "2.6 图表说明", 2)
    body(doc, "软件提供三项可视化，全部由当前输入与模型输出实时生成：", indent=True)
    table(
        doc,
        ["图", "横轴", "纵轴", "图例", "用途"],
        [
            ["概率柱状图", "目标物种（红耳鹎/池鹭/白鹡鸰）", "预测出现概率（0–1）", "预测出现概率", "比较同一次条件下三个物种的风险高低"],
            ["月度风险曲线", "月份（1–12 月）", "预测出现概率（0–1）", "当前物种、判定阈值", "看同一地点全年概率变化，选最佳月份"],
            ["概率分布直方图", "最高概率区间（0–1）", "清单数（条）", "清单数", "看一批清单的整体风险分布是否集中"],
        ],
        widths=[3.0, 3.8, 2.8, 2.4, 3.0],
    )
    body(
        doc,
        "柱状图的纵轴固定为 0–1，避免不同次预测之间视觉误判；月度曲线中的水平线是判定阈值，"
        "曲线高于该线的月份即达到“中”及以上风险；直方图的横轴按 0.1 分箱，纵轴计数单位是“条清单”。",
    )

    heading(doc, "2.7 模型说明页", 2)
    body(
        doc,
        "第三页把模型的关键信息集中展示：三个物种的模型类型、判定阈值、2025 年测试的 PR-AUC、ROC-AUC 与 F1，"
        "13 个输入特征，以及四条适用边界。用户不需要看代码就能知道“这个概率有多可信、能用到哪里”。",
    )
    picture(doc, SHOTS / "info.png", 15.6, "图 4  模型说明页：测试指标、输入特征与适用边界")

    heading(doc, "2.8 扩展功能及实际用途", 2)
    table(
        doc,
        ["扩展功能", "实际用途"],
        [
            ["批量 CSV 预测", "一次评估多条候选日期/地点，适合安排一周或一个月的观察计划"],
            ["结果导出 CSV", "把概率与等级带到表格软件，做排序、筛选与统计"],
            ["12 个月风险曲线", "固定地点与天气，回答“哪个月去最合适”，并直接给出最佳月份"],
            ["首选物种与推荐文本", "把三个概率转成一句可执行的建议，降低解读门槛"],
            ["输入校验与逐行报错", "批量导入时定位到具体行号，避免整份文件重填"],
            ["模型说明页", "展示指标与边界，防止把相对风险当成绝对结论"],
            ["样例文件随包分发", "安装后即可点击“加载示例”，无需另外准备数据"],
        ],
        widths=[4.6, 10.4],
    )
    page_break(doc)


# --------------------------------------------------------------------- 三、总结
def build_summary(doc: Document) -> None:
    heading(doc, "三、项目总结")

    heading(doc, "3.1 项目完成情况", 2)
    body(
        doc,
        "四个阶段全部完成。数据侧采集到 8 327 条 eBird occurrence、890 条 iNaturalist 记录和 5 844 天天气，"
        "重构出 582 条清单级建模样本，并按时间切分为 220/114/248。",
    )
    body(
        doc,
        "模型侧比较了 2 种参照方法与 5 种机器学习模型，完成调参、三套特征方案比较、阈值与软投票改进、"
        "案例分析和随机种子稳定性检验，最终在 2025 年测试集上得到地图模型 PR-AUC 0.782、0.458、0.560。",
    )
    body(
        doc,
        "软件侧交付了 Windows 桌面应用与安装程序：三页签界面、两种输入方式、逐字段校验、三项可视化、"
        "批量导出，安装向导 41.9 MB，支持选择安装位置与是否创建桌面快捷方式。",
    )

    heading(doc, "3.2 主要难点及解决效果", 2)
    body(
        doc,
        "难点一：观测努力偏差。同一次清单里“记录到多少种、多少只”与目标物种是否出现高度相关，"
        "模型很容易学到“记录多就出现”。解决办法是把特征拆成两套：地图模型完全不用努力特征，"
        "用于面向用户的预测；调查条件模型加入努力特征，只用于解释已有清单。"
        "对比结果显示，加入努力特征后 PR-AUC 从 0.749 提升到 0.887，"
        "说明这部分信息量很大，也说明不用它是必要的取舍。",
    )
    body(
        doc,
        "难点二：样本量与正例不平衡。池鹭只有 196 条正例，验证集 PR-AUC 仅 0.278。"
        "解决办法是改用 PR-AUC 为主指标、按验证集选 F1 阈值，并用三模型软投票提升召回（0.538 → 0.731）。"
        "效果是池鹭模型更适合“高召回筛查”，但精确率只有 0.374，这一点已写进 README 与界面说明。",
    )
    body(
        doc,
        "难点三：打包体积与运行环境。目标机器是机房 Windows，不能假设已安装 Python，"
        "而单文件打包被指南禁止。解决办法是用 NuGet 版 CPython 独立目录 + Windows 轮子 + 自编译启动器，"
        "删除 include、libs、pip、tests 后把目录压到 212 MB，LZMA 压缩后安装包 41.9 MB，满足 100 MB 限制。",
    )
    body(
        doc,
        "难点四：界面中文与显示效果。Dear PyGui 默认字体不含中文，直接用会显示方块。"
        "解决办法是从 Noto Sans CJK 子集化出 189 KB 的字体随包分发，并为卡片、图表、表格分别设置主题，"
        "解决了表头黑底黑字、图表坐标区高亮色带等问题。",
    )

    heading(doc, "3.3 现有局限", 2)
    bullet(doc, "样本量小：582 条清单、128 个网格，池鹭与白鹡鸰的测试指标波动较大，概率绝对值偏高（Brier 0.19–0.25）。")
    bullet(doc, "缺少生境特征：没有使用公园面积、水域比例等 OSM 特征，只能定位“哪里”，不能解释“为什么”。")
    bullet(doc, "空间泛化未验证：没有做按网格留出的空间外推评估，模型不能外推到南宁市以外。")
    bullet(doc, "时间漂移：白鹡鸰从 2024 到 2025 年指标下降明显，说明物种分布或观察行为在变化，模型需要定期重训。")
    bullet(doc, "应用为单机版：不联网、不能多人共享，天气需要用户自行填写。")

    heading(doc, "3.4 后续可改进方向", 2)
    bullet(doc, "补充 OSM 生境特征，并检验其与经纬度共线后的增量价值。")
    bullet(doc, "引入空间分块交叉验证与概率校准（Platt / Isotonic），让概率更接近真实频率。")
    bullet(doc, "按季度增量更新数据并重训模型，缓解时间漂移。")
    bullet(doc, "增加地图视图，把风险等级直接画在南宁市底图上。")
    page_break(doc)


# ------------------------------------------------------------------- 附录
def build_appendix(doc: Document) -> None:
    heading(doc, "附录 A  从源码到安装程序的打包流程")

    body(doc, "打包在 Linux 上交叉完成，使用三个工具：NuGet 版 CPython、mingw-w64 与 NSIS 3.09。")
    table(
        doc,
        ["步骤", "命令", "产出"],
        [
            ["1. 组装运行目录", "bash 04-软件交付/build/build_windows_app.sh", "stage/：BirdMap.exe + app/ + python/"],
            ["2. 生成安装程序", "bash 04-软件交付/build/build_installer.sh", "dist/NanningBirdMap-1.0.0-win64-setup.exe"],
        ],
        widths=[3.4, 7.8, 3.8],
    )
    body(doc, "第 1 步内部依次完成：", indent=True)
    bullet(doc, "下载 https://www.nuget.org/api/v2/package/python/3.14.8 并解压出 tools/ 作为 python/；")
    bullet(doc, "用 pip download 下载 cp314 / win_amd64 的 numpy、scipy、pandas、scikit-learn、joblib、threadpoolctl、dearpygui，以及 narwhals、cloudpickle、python-dateutil、six、tzdata 五个间接依赖，解压到 python/Lib/site-packages；")
    bullet(doc, "删除 include、libs、pip、tests、*.lib，把 python/ 从 223 MB 压到 174 MB；")
    bullet(doc, "复制 app/，用 windres 编译图标资源、gcc -mwindows 编译 launcher.c，得到 BirdMap.exe。")
    body(
        doc,
        "第 2 步用 makensis 调用 installer.nsi（MUI2 界面、Unicode、SetCompressor /SOLID lzma），"
        "生成 5 页安装向导：欢迎、选择安装位置、组件（是否创建桌面快捷方式）、安装、完成；"
        "同时写入卸载信息、开始菜单快捷方式与 EstimatedSize。",
    )
    body(
        doc,
        "体积核算：python/ 212 MB + app/ 2.6 MB + BirdMap.exe 0.23 MB，经 LZMA 整体压缩后为 41.9 MB，"
        "安装后占用约 209 MB。",
    )

    heading(doc, "附录 B  指南四验收要求逐条对照")
    table(
        doc,
        ["要求", "实现与证据"],
        [
            ["Windows 桌面应用", "Dear PyGui 程序，启动器 BirdMap.exe，安装包已生成"],
            ["至少两种数据输入方式", "手动录入 + CSV 批量导入（图 1、图 2）"],
            ["输入缺失或格式错误给出明确提示", "逐字段校验与逐行报错（图 3、2.5 节表格）"],
            ["调用模型展示预测结果并标明含义", "三物种概率、风险等级、判定阈值、首选物种与推荐文本（图 1）"],
            ["至少两项数据可视化，含图例/单位/坐标含义", "柱状图、月度曲线、直方图（2.6 节表格）"],
            ["扩展功能并说明用途", "批量导出、月度曲线、模型说明页、样例随包分发（2.8 节）"],
            ["从源码构建可执行程序，非单文件", "launcher.c + BirdMap.exe + app/ + python/（附录 A）"],
            ["安装程序 < 100 MB", "41.9 MB（附录 A）"],
            ["安装向导支持选择安装位置", "MUI 目录页，默认 C:\\Program Files\\NanningBirdMap"],
            ["安装向导支持是否创建桌面快捷方式", "组件页勾选项，可取消"],
            ["README 记录打包工具、命令、步骤", "04-软件交付/README.md 第 6、7 节"],
            ["样例文件随包分发并说明位置", "安装目录\\app\\assets\\sample_input.csv（2.2、2.4 节）"],
        ],
        widths=[6.2, 8.8],
    )


def main() -> None:
    doc = Document()
    setup_document(doc)
    add_page_number_footer(doc)
    build_cover(doc)
    build_overview(doc)
    build_manual(doc)
    build_summary(doc)
    build_appendix(doc)
    doc.save(OUT)
    print(f"已生成：{OUT}")


if __name__ == "__main__":
    main()
