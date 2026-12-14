"""Build the Guide 3 DOCX report from the experiment outputs."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "modeling"
FIG = OUT / "figures"
DOCS = ROOT / "docs"

REPO_URL = "https://github.com/Samambaia222/nanning-bird-map"
REPORT_DATE = "2026 年 12 月"

SPECIES = ["红耳鹎", "池鹭", "白鹡鸰"]
METHOD_ORDER = [
    "prevalence_baseline",
    "season_rule_baseline",
    "logistic",
    "random_forest",
    "extra_trees",
    "hist_gb",
    "knn",
]
METHOD_LABELS = {
    "prevalence_baseline": "训练集阳性率参照",
    "season_rule_baseline": "月份规则参照",
    "logistic": "逻辑回归",
    "random_forest": "随机森林",
    "extra_trees": "极端随机树",
    "hist_gb": "直方图梯度提升",
    "knn": "K 近邻",
}
SCHEME_LABELS = {
    "env": "环境时空",
    "env_effort": "环境时空+观测努力",
    "env_effort_inat": "环境时空+观测努力+iNat",
}
METRIC_LABELS = {
    "pr_auc": "PR-AUC",
    "roc_auc": "ROC-AUC",
    "brier": "Brier",
    "f1": "F1",
    "precision": "精确率",
    "recall": "召回率",
    "accuracy": "准确率",
}


def read_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(OUT / name)


def f3(value: float) -> str:
    if pd.isna(value):
        return "—"
    return f"{value:.3f}"


def f2(value: float) -> str:
    if pd.isna(value):
        return "—"
    return f"{value:.2f}"


def ci_text(mean: float, lower: float, upper: float) -> str:
    return f"{mean:.3f} [{lower:.3f}, {upper:.3f}]"


def set_cell_text(cell, text: str, size: float = 8.5, bold: bool = False) -> None:
    cell.text = ""
    paragraph = cell.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(str(text))
    run.bold = bold
    run.font.size = Pt(size)
    run.font.name = "宋体"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER


def shade_cell(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    tc_pr.append(shading)


def add_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    widths: list[float] | None = None,
    font_size: float = 8.5,
) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    header_cells = table.rows[0].cells
    for index, header in enumerate(headers):
        set_cell_text(header_cells[index], header, font_size, bold=True)
        shade_cell(header_cells[index], "D9E2F3")
    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            set_cell_text(cells[index], value, font_size)
    if widths:
        for row in table.rows:
            for index, width in enumerate(widths):
                row.cells[index].width = Inches(width)
    for row in table.rows:
        tr_pr = row._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        tr_pr.append(cant_split)


def add_caption(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(text)
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(80, 80, 80)
    run.font.name = "宋体"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")


def add_body(doc: Document, text: str, bold: bool = False) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.first_line_indent = Pt(21)
    paragraph.paragraph_format.line_spacing = 1.5
    paragraph.paragraph_format.space_after = Pt(4)
    run = paragraph.add_run(text)
    run.bold = bold
    run.font.size = Pt(10.5)
    run.font.name = "宋体"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")


def add_bullet(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph(style="List Bullet")
    paragraph.paragraph_format.line_spacing = 1.4
    run = paragraph.add_run(text)
    run.font.size = Pt(10.5)
    run.font.name = "宋体"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")


def add_heading(doc: Document, text: str, level: int = 1) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(10 if level == 1 else 8)
    paragraph.paragraph_format.space_after = Pt(4)
    paragraph.paragraph_format.keep_with_next = True
    run = paragraph.add_run(text)
    run.bold = True
    run.font.name = "黑体"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "黑体")
    run.font.size = Pt(16 if level == 1 else 13 if level == 2 else 11.5)
    run.font.color.rgb = RGBColor(0, 0, 0)


def add_figure(doc: Document, filename: str, caption: str, width: float = 6.25) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    run.add_picture(str(FIG / filename), width=Inches(width))
    add_caption(doc, caption)


def add_page_number_footer(section) -> None:
    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    run.font.size = Pt(9)
    run.font.name = "宋体"


def configure_document() -> Document:
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.2)
    section.left_margin = Cm(2.4)
    section.right_margin = Cm(2.2)

    normal = doc.styles["Normal"]
    normal.font.name = "宋体"
    normal._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")
    normal.font.size = Pt(10.5)
    normal.paragraph_format.line_spacing = 1.5

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = header.add_run("南宁城市观鸟地图 · 指南三建模实验报告")
    run.font.size = Pt(8.5)
    run.font.color.rgb = RGBColor(120, 120, 120)
    run.font.name = "宋体"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")
    add_page_number_footer(section)
    return doc


def add_title_page(doc: Document) -> None:
    for _ in range(3):
        doc.add_paragraph()
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("南宁城市观鸟地图")
    run.bold = True
    run.font.name = "黑体"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "黑体")
    run.font.size = Pt(26)

    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("指南三：模型训练与对比实验报告")
    run.bold = True
    run.font.name = "黑体"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "黑体")
    run.font.size = Pt(20)

    doc.add_paragraph()
    doc.add_paragraph()
    for text in (
        "课程：机器学习实战",
        "项目：南宁城市观鸟地图",
        "阶段：模型比较、调参、数据方案、案例分析与最终测试",
        f"代码仓库：{REPO_URL}",
        f"日期：{REPORT_DATE}",
    ):
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(text)
        run.font.size = Pt(11)
        run.font.name = "宋体"
        run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")
    doc.add_page_break()


def add_abstract(doc: Document) -> None:
    add_heading(doc, "摘要", 1)
    add_body(
        doc,
        "本阶段使用指南二形成的 582 条观鸟清单、128 个网格和 35 个字段，"
        "把红耳鹎、池鹭、白鹡鸰的出现情况分别作为三个二分类任务。"
        "数据按年份划分为 2021—2023 年训练集 220 条、2024 年验证集 114 条、"
        "2025 年最终测试集 248 条；所有模型比较、调参、案例分析和稳定性检验"
        "只使用训练集与验证集，2025 年测试集在最后一步才启用。"
    )
    add_body(
        doc,
        "实验比较了训练集阳性率、月份规则两种非机器学习参照，以及逻辑回归、"
        "随机森林、极端随机树、直方图梯度提升和 K 近邻五种机器学习方法。"
        "在环境时空特征下，验证集 PR-AUC 分别为红耳鹎 0.749、池鹭 0.278、"
        "白鹡鸰 0.720；调参后红耳鹎随机森林提升到 0.749，白鹡鸰极端随机树"
        "提升到 0.720，池鹭因调参后 Brier 明显变差而保留初始逻辑回归。"
        "加入观测努力特征后，三个物种的 PR-AUC 分别提高到 0.887、0.436、"
        "0.856，但这类特征在未调查网格上不可得，因此只保留为调查条件模型。"
    )
    add_body(
        doc,
        "最终测试中，地图模型的 PR-AUC 为红耳鹎 0.782、池鹭 0.458、"
        "白鹡鸰 0.560；调查条件模型为 0.922、0.698、0.768。红耳鹎表现稳定，"
        "池鹭因阳性样本少而置信区间较宽，白鹡鸰从 2024 到 2025 年出现明显"
        "时间漂移。结论是：环境时空特征可以支持红耳鹎的粗略制图，池鹭和"
        "白鹡鸰只宜作为辅助图层；下一步应补充水体、植被和土地利用特征，"
        "并采用 occupancy 模型显式处理“未记录不等于不存在”的检测偏差。"
    )
    add_body(
        doc,
        "代码、数据划分、全部验证结果、模型文件和本报告均保存在代码仓库中，"
        f"仓库地址：{REPO_URL}。",
        bold=False,
    )
    doc.add_page_break()


def add_task_section(doc: Document, summary: dict) -> None:
    add_heading(doc, "1 建模任务与实验设置", 1)
    add_heading(doc, "1.1 任务定义与数据划分", 2)
    add_body(
        doc,
        "三个物种各自建立一个二分类模型：清单中出现该物种记为 1，未出现记为 0。"
        "这里的 0 表示“本次清单未记录”，不等同于该物种绝对不存在；"
        "这一检测偏差是后续解释指标时必须注意的限制。"
        "数据时间范围为 2011-12-01 至 2025-12-29，共 582 条清单、128 个网格。"
    )
    data = summary["data"]
    rows = []
    for split, label in (("train", "训练集（≤2023）"), ("valid", "验证集（2024）"), ("test", "测试集（2025）")):
        subset = pd.read_csv(ROOT / "data/processed/datasets/final_dataset.csv")
        part = subset[subset["split"] == split]
        rows.append(
            [
                label,
                str(len(part)),
                f"{part['y_红耳鹎'].mean():.3f}",
                f"{part['y_池鹭'].mean():.3f}",
                f"{part['y_白鹡鸰'].mean():.3f}",
            ]
        )
    add_table(
        doc,
        ["数据子集", "清单数", "红耳鹎阳性率", "池鹭阳性率", "白鹡鸰阳性率"],
        rows,
        widths=[1.7, 1.0, 1.5, 1.4, 1.4],
    )
    add_caption(doc, "表 1-1  数据划分与三个物种的阳性率")
    add_body(
        doc,
        "验证集池鹭阳性率只有 0.228，低于训练集的 0.364，因此池鹭的验证指标"
        "天然更不稳定；三个子集的物种阳性率并不完全一致，这也是后续使用"
        "PR-AUC、Brier 和置信区间而不是只看准确率的原因。"
    )

    add_heading(doc, "1.2 输入特征与三套数据方案", 2)
    add_body(
        doc,
        "环境时空特征包括月份、周次、星期、小时、经纬度、最高温、最低温、"
        "温差、降水、最大风速、平均湿度和是否降雨，共 13 个字段。"
        "观测努力特征为清单记录数、个体数和网格历史清单数；iNat 特征为"
        "网格内 iNaturalist 记录数和物种数。三套方案分别为："
    )
    add_bullet(doc, "环境时空（env）：13 个特征，只使用调查前可获得的日期、位置和天气信息，用于最终地图。")
    add_bullet(doc, "环境时空+观测努力（env_effort）：16 个特征，用于分析“已有清单在什么调查强度下更容易记录到物种”。")
    add_bullet(doc, "环境时空+观测努力+iNat（env_effort_inat）：18 个特征，用于检验多源数据是否带来额外信息。")
    add_body(
        doc,
        "为避免目标泄漏，所有方案都没有使用 year、grid_id、n_species、"
        "物种名录文本，也没有使用与目标物种直接对应的 eBird 记录字段。"
        "经纬度保留为连续变量，让树模型自行学习空间分区；没有做网格目标编码，"
        "因为 128 个网格对 220 条训练样本来说过细，容易过拟合。"
    )

    add_heading(doc, "1.3 评价指标与防泄漏规则", 2)
    add_body(
        doc,
        "以 PR-AUC 为主要指标，因为它对阳性样本少、类别不平衡的任务更敏感；"
        "同时报告 ROC-AUC、Brier、F1、精确率和召回率。Brier 衡量概率校准，"
        "F1、精确率和召回率在 0.5 阈值下计算；改进阶段允许在验证集上重新选择"
        "阈值，但测试集只使用验证集确定的阈值。"
    )
    add_body(
        doc,
        "实验规则如下：第一，测试集在模型比较、调参、特征方案选择、案例分析和"
        "稳定性检验中完全不参与；第二，所有选择只看 2024 年验证集；第三，"
        "确定最终方案后，才用训练集+验证集重新拟合，并在 2025 年测试集上"
        "评估一次；第四，五种机器学习方法使用相同的数据划分、相同的输入特征"
        "和相同的预处理流程，保证比较公平。"
    )


def add_model_section(doc: Document, comparison: pd.DataFrame, tuning: pd.DataFrame) -> None:
    add_heading(doc, "2 模型比较与参数调整", 1)
    add_heading(doc, "2.1 五种机器学习方法与初始参数", 2)
    add_body(
        doc,
        "五种方法覆盖线性模型、装袋树、极端随机树、梯度提升和距离模型，"
        "能够代表不同的归纳偏好。各模型先使用一组初始参数，不针对验证集"
        "逐个调参；初始参数和预处理方式见表 2-1。类别不平衡通过 class_weight"
        "或树模型的类别权重处理，缺失值用中位数填补，逻辑回归和 K 近邻额外"
        "做标准化。"
    )
    param_rows = [
        ["逻辑回归", "C=1.0；class_weight=balanced", "中位数填补 + 标准化", "线性边界，可解释"],
        ["随机森林", "300 棵树；叶最小样本=2；max_features=sqrt", "中位数填补", "装袋树，稳健"],
        ["极端随机树", "300 棵树；叶最小样本=2；max_features=sqrt", "中位数填补", "更强随机性"],
        ["直方图梯度提升", "200 轮；学习率=0.08；最大叶节点=31", "中位数填补", "逐步修正残差"],
        ["K 近邻", "k=15；距离加权", "中位数填补 + 标准化", "局部相似样本"],
    ]
    add_table(
        doc,
        ["方法", "初始参数", "预处理", "特点"],
        param_rows,
        widths=[1.35, 2.55, 1.65, 1.45],
        font_size=8.2,
    )
    add_caption(doc, "表 2-1  五种机器学习方法的初始参数")

    add_heading(doc, "2.2 验证集上的模型比较", 2)
    add_body(
        doc,
        "表 2-2 至表 2-4 给出环境时空特征下的验证结果。每个物种都加入两个"
        "非机器学习参照：训练集阳性率（常数预测）和月份规则（按训练集各月"
        "阳性率做平滑查表）。前者代表“完全不利用特征”的下限，后者代表"
        "“只利用季节”的简单规则。"
    )
    for species in SPECIES:
        subset = comparison[
            (comparison["species"] == species)
            & (comparison["feature_set"] == "env")
            & (comparison["method"].isin(METHOD_ORDER))
        ].copy()
        subset["order"] = subset["method"].map({m: i for i, m in enumerate(METHOD_ORDER)})
        subset = subset.sort_values("order")
        rows = [
            [
                METHOD_LABELS[row["method"]],
                f3(row["pr_auc"]),
                f3(row["roc_auc"]),
                f3(row["brier"]),
                f3(row["f1"]),
                f3(row["precision"]),
                f3(row["recall"]),
            ]
            for _, row in subset.iterrows()
        ]
        add_table(
            doc,
            ["方法", "PR-AUC", "ROC-AUC", "Brier", "F1", "精确率", "召回率"],
            rows,
            widths=[1.65, 0.78, 0.78, 0.68, 0.68, 0.72, 0.72],
            font_size=8.0,
        )
        add_caption(doc, f"表 2-{2 + SPECIES.index(species)}  {species}的验证集模型比较（环境时空特征）")

    add_figure(doc, "fig_01_model_comparison.png", "图 1  五种机器学习模型的验证集 PR-AUC（环境时空特征）")

    add_body(
        doc,
        "模型表现并不存在“一个模型通吃”的情况。红耳鹎的随机森林 PR-AUC 为"
        "0.732，高于阳性率参照 0.614，但直方图梯度提升只有 0.595，ROC-AUC"
        "接近 0.5，说明该模型在这个小样本任务上没有学到稳定排序。池鹭整体"
        "最弱：随机森林 PR-AUC 0.294 略高，但 F1 只有 0.217；逻辑回归 PR-AUC"
        "0.278，F1 0.412，精确率与召回率更均衡，因此池鹭选择逻辑回归作为"
        "初始入选模型。白鹡鸰的随机森林和极端随机树 PR-AUC 分别为 0.697、"
        "0.695，均略高于月份规则的 0.638，但优势不大。"
    )
    add_body(
        doc,
        "从基线角度看，红耳鹎的阳性率参照已经有 0.614 的 PR-AUC，说明该物种"
        "本身常见，模型必须明显超过这个下限才有实际价值；白鹡鸰的月份规则"
        "达到 0.638，说明季节是主要信号，环境模型只在此基础上增加了有限信息。"
        "池鹭的月份规则反而低于阳性率参照，说明其季节规律不稳定，不能简单"
        "用“某几个月更容易出现”来解释。"
    )

    add_heading(doc, "2.3 参数调整", 2)
    add_body(
        doc,
        "调参只针对每个物种表现最有改进空间的模型：红耳鹎调随机森林，池鹭调"
        "逻辑回归，白鹡鸰调极端随机树。每次只改变模型参数，数据划分、特征"
        "和评价指标保持不变。表 2-5 汇总初始参数与最终参数；完整网格结果在"
        "reports/modeling/tuning_results.csv。"
    )
    rows = []
    for species in SPECIES:
        subset = tuning[tuning["species"] == species]
        initial = subset[subset["is_initial"]].iloc[0]
        selected = subset[subset["selected"]].iloc[0]
        rows.append(
            [
                species,
                METHOD_LABELS[selected["method"]],
                compact_params(initial["params_json"]),
                compact_params(selected["params_json"]),
                f3(initial["pr_auc"]),
                f3(selected["pr_auc"]),
                "采用调参后" if bool(selected["selected"]) and not bool(initial["selected"]) else "保留初始",
            ]
        )
    add_table(
        doc,
        ["物种", "模型", "初始参数", "最终参数", "初始 PR-AUC", "最终 PR-AUC", "决定"],
        rows,
        widths=[0.65, 0.95, 1.65, 1.65, 0.82, 0.82, 0.78],
        font_size=7.8,
    )
    add_caption(doc, "表 2-5  调参前后对比")
    add_figure(doc, "fig_02_tuning.png", "图 2  调参前后验证集 PR-AUC")

    add_body(
        doc,
        "红耳鹎从 300 棵树、叶最小样本 2 调整为 200 棵树、叶最小样本 1，"
        "PR-AUC 从 0.732 提升到 0.749，Brier 从 0.219 微升到 0.221，"
        "属于可接受的排序收益。白鹡鸰从 300 棵树、叶最小样本 2 调整为"
        "200 棵树、最大深度 5、叶最小样本 4，PR-AUC 从 0.695 提升到 0.720，"
        "Brier 基本不变。池鹭网格中最好的 PR-AUC 为 0.289，但 Brier 从"
        "0.238 恶化到 0.313；这意味着概率整体偏高，虽然排序略好，却不再"
        "适合直接当作出现概率使用，因此保留初始逻辑回归。"
    )
    add_body(
        doc,
        "调参收益有限，说明当前瓶颈不主要在超参数，而在样本量、特征表达和"
        "标签质量。尤其是池鹭，验证集只有 26 个阳性样本，PR-AUC 在 0.28 附近"
        "时，参数微调很容易被个别样本左右。"
    )


def compact_params(params_json: str) -> str:
    try:
        params = json.loads(params_json)
    except Exception:
        return str(params_json)[:30]
    name_map = {
        "n_estimators": "树数",
        "max_depth": "深度",
        "min_samples_leaf": "叶样本",
        "max_features": "特征数",
        "C": "C",
        "class_weight": "权重",
    }
    parts = []
    for key, value in params.items():
        if key == "class_weight":
            if value == "balanced":
                value = "平衡"
            elif isinstance(value, dict):
                value = "/".join(str(v) for v in value.values())
        parts.append(f"{name_map.get(key, key)}={value}")
    return "，".join(parts)


def add_scheme_section(doc: Document, scheme: pd.DataFrame, curve: pd.DataFrame) -> None:
    add_heading(doc, "3 数据方案比较", 1)
    add_heading(doc, "3.1 三套特征方案", 2)
    add_body(
        doc,
        "三套方案使用同一物种的同一个入选模型和同一组参数，只改变输入特征。"
        "结果见表 3-1 和图 3(a)。"
    )
    rows = []
    for species in SPECIES:
        for scheme_name in ("env", "env_effort", "env_effort_inat"):
            row = scheme[
                (scheme["species"] == species) & (scheme["scheme"] == scheme_name)
            ].iloc[0]
            rows.append(
                [
                    species,
                    SCHEME_LABELS[scheme_name],
                    str(int(row["n_features"])),
                    f3(row["pr_auc"]),
                    f3(row["roc_auc"]),
                    f3(row["brier"]),
                    f3(row["f1"]),
                ]
            )
    add_table(
        doc,
        ["物种", "数据方案", "特征数", "PR-AUC", "ROC-AUC", "Brier", "F1"],
        rows,
        widths=[0.65, 1.75, 0.62, 0.75, 0.75, 0.68, 0.68],
        font_size=7.9,
    )
    add_caption(doc, "表 3-1  三套数据方案的验证集结果")
    add_figure(doc, "fig_03_data_scheme.png", "图 3  数据方案与训练样本量比较")

    add_body(
        doc,
        "观测努力特征带来非常明显的提升：红耳鹎 PR-AUC 从 0.749 升到 0.887，"
        "池鹭从 0.278 升到 0.436，白鹡鸰从 0.720 升到 0.856。原因是清单"
        "记录数、个体数和网格历史清单数既反映调查强度，也与“是否容易记录到"
        "目标物种”相关。但这种提升不能直接用于地图：对一个尚未调查的网格，"
        "这些特征在预测时并不知道，使用它们会造成“事后信息”依赖。"
    )
    add_body(
        doc,
        "再加入 iNat 特征后，三个物种的 PR-AUC 反而都略低于“环境+努力”方案："
        "红耳鹎 0.875 对 0.887，池鹭 0.423 对 0.436，白鹡鸰 0.844 对 0.856。"
        "这说明在当前网格尺度上，iNat 记录数没有提供超出观测努力的增量信息，"
        "还可能引入平台覆盖差异。因此最终地图不使用 iNat 特征，只把它保留在"
        "数据方案比较中作为对照。"
    )
    add_body(
        doc,
        "据此确定两个用途不同的模型：地图模型只使用环境时空特征，用于对未调查"
        "网格做相对风险排序；调查条件模型使用环境+观测努力，用于解释已有清单"
        "在什么调查强度下更容易记录到物种，不用于外推地图。"
    )

    add_heading(doc, "3.2 训练样本量比较", 2)
    add_body(
        doc,
        "在环境时空方案下，分别使用 50%、75%、100% 的训练样本，验证集保持"
        "不变，结果见表 3-2 和图 3(b)。"
    )
    rows = []
    for species in SPECIES:
        subset = curve[curve["species"] == species].sort_values("train_fraction")
        for _, row in subset.iterrows():
            rows.append(
                [
                    species,
                    f"{int(round(row['train_fraction'] * 100))}%",
                    str(int(row["n_train"])),
                    f3(row["pr_auc"]),
                    f3(row["roc_auc"]),
                    f3(row["brier"]),
                    f3(row["f1"]),
                ]
            )
    add_table(
        doc,
        ["物种", "训练比例", "训练样本数", "PR-AUC", "ROC-AUC", "Brier", "F1"],
        rows,
        widths=[0.7, 0.8, 0.95, 0.78, 0.78, 0.68, 0.68],
        font_size=7.9,
    )
    add_caption(doc, "表 3-2  不同训练样本量下的验证集结果（环境时空特征）")

    add_body(
        doc,
        "红耳鹎从 110 条增加到 220 条时，PR-AUC 从 0.682 提高到 0.749，"
        "说明增加样本仍然有效。池鹭从 110 条到 220 条时，PR-AUC 从 0.328"
        "降到 0.278，白鹡鸰基本持平（0.717 到 0.720）；这并不表示“数据越少"
        "越好”，而是说明在当前特征和标签定义下，新增样本没有提供可学习的"
        "稳定信号，反而改变了阳性率。继续补充同类清单的边际收益很低，"
        "下一步应优先补充能区分微生境的特征，而不是单纯增加记录数。"
    )


def add_case_section(doc: Document, subgroup: pd.DataFrame, improvement: pd.DataFrame, cases: pd.DataFrame) -> None:
    add_heading(doc, "4 案例分析与模型改进", 1)
    add_heading(doc, "4.1 分组表现", 2)
    add_body(
        doc,
        "表 4-1 按季节汇总验证集表现。分组指标只用于诊断，不用于重新选择模型；"
        "当某组阳性样本很少时，PR-AUC 和 ROC-AUC 的波动会很大，应结合样本数"
        "阅读。"
    )
    rows = []
    season_order = ["春季", "夏季", "秋季", "冬季"]
    for species in SPECIES:
        subset = subgroup[
            (subgroup["species"] == species) & (subgroup["group_type"] == "季节")
        ].copy()
        subset["order"] = subset["group"].map({s: i for i, s in enumerate(season_order)})
        for _, row in subset.sort_values("order").iterrows():
            rows.append(
                [
                    species,
                    row["group"],
                    str(int(row["n"])),
                    str(int(row["positive"])),
                    f3(row["pr_auc"]),
                    f3(row["roc_auc"]),
                    f3(row["f1"]),
                ]
            )
    add_table(
        doc,
        ["物种", "季节", "样本数", "阳性数", "PR-AUC", "ROC-AUC", "F1"],
        rows,
        widths=[0.65, 0.7, 0.7, 0.65, 0.78, 0.78, 0.68],
        font_size=7.8,
    )
    add_caption(doc, "表 4-1  分季节验证集表现")
    add_figure(doc, "fig_07_subgroup.png", "图 4  分季节验证集 PR-AUC")

    add_body(
        doc,
        "红耳鹎在夏季和秋季的 PR-AUC 较高（0.852、0.898），冬季和春季较低"
        "（0.702、0.732）；但冬季 ROC-AUC 只有 0.359、秋季只有 0.350，"
        "说明模型主要学到了“什么季节更常见”，在同一季节内部对具体清单的"
        "排序并不好。池鹭春季 ROC-AUC 只有 0.332，夏季 0.602、冬季 0.563，"
        "分组波动很大；春季 34 条中只有 8 条阳性，指标很容易被个别样本左右。"
        "白鹡鸰秋季 PR-AUC 0.852、冬季 0.780，但夏季只有 0.508、春季 0.523，"
        "说明夏秋之间的环境差异没有被现有特征充分表达。"
    )
    add_body(
        doc,
        "按观测努力分组，红耳鹎高努力组 PR-AUC 0.875，中努力组只有 0.588；"
        "这并不表示模型使用了观测努力特征（地图模型没有使用），而是说明"
        "高努力网格本身更容易记录到红耳鹎，存在明显的调查偏差。按 iNat 覆盖"
        "分组，红耳鹎有 iNat 记录组 PR-AUC 0.810、无 iNat 组 0.483，差异"
        "同样可能来自城市公园与偏远网格的覆盖差异。因此地图模型的空间输出"
        "需要结合调查覆盖图一起解读，不能把高概率直接当成真实多度。"
    )

    add_heading(doc, "4.2 典型案例", 2)
    selected_cases = []
    for species in SPECIES:
        subset = cases[cases["species"] == species]
        tp = subset[subset["case_type"] == "高置信正确"].head(1)
        error = subset[subset["case_type"].isin(["高置信误报", "漏报"])].head(1)
        selected_cases.extend([tp, error])
    selected = pd.concat(selected_cases, ignore_index=True)
    rows = []
    for _, row in selected.iterrows():
        latitude, longitude = str(row["grid_id"]).split(",")
        rows.append(
            [
                row["species"],
                row["case_type"],
                str(row["date"]),
                latitude,
                longitude,
                row["season"],
                str(int(row["y_true"])),
                f3(row["proba"]),
                f3(row["threshold"]),
                "出现" if int(row["pred"]) == 1 else "未出现",
            ]
        )
    add_table(
        doc,
        ["物种", "案例类型", "日期", "纬度", "经度", "季节", "真实", "概率", "阈值", "判定"],
        rows,
        widths=[0.55, 0.82, 0.8, 0.55, 0.6, 0.5, 0.4, 0.48, 0.48, 0.5],
        font_size=7.2,
    )
    add_caption(doc, "表 4-2  六个代表性验证案例")

    add_body(
        doc,
        "红耳鹎的高置信正确案例发生在 2024-06-22 的 22.79,108.39 网格，"
        "夏季、32.6℃、10 条记录、16 只个体，模型概率 0.915，清单确实记录到"
        "红耳鹎。高置信误报发生在同一网格的 2024-01-05，冬季、22.9℃、"
        "6 条记录、72 只个体，模型概率 0.862，但清单没有记录到该物种。"
        "同一网格在冬夏之间出现“高概率但未记录”，说明模型可能把城市公园的"
        "常年适宜性学成了高概率，而冬季的局地移动或漏记没有被特征捕捉。"
    )
    add_body(
        doc,
        "池鹭的两个案例都发生在冬季、相近网格：2024-12-21 的概率 0.675，"
        "真实为 1；2024-12-28 的概率 0.669，真实为 0。两条清单的记录数、"
        "个体数和网格历史清单数都很接近，现有天气与位置特征几乎无法区分，"
        "这是池鹭 PR-AUC 低、置信区间宽的直接原因。白鹡鸰的高置信误报发生在"
        "2024-11-10 的 22.84,108.26，只有 8 条记录、1 次网格历史清单，"
        "概率 0.703；漏报发生在 2024-07-15 的 23.40,108.50，夏季 33.4℃、"
        "33 条记录、80 只个体，概率只有 0.350。前者说明低努力场景容易误报，"
        "后者说明模型对城市外围夏季点的外推不足。"
    )

    add_heading(doc, "4.3 模型改进", 2)
    add_body(
        doc,
        "根据案例分析，改进集中在两个方向：一是调整判定阈值，减少高概率漏报；"
        "二是对池鹭使用逻辑回归、随机森林和极端随机树的软投票，利用不同模型"
        "的互补排序。改进只在验证集上选择，不碰测试集。"
    )
    rows = []
    for species in SPECIES:
        subset = improvement[improvement["species"] == species]
        for _, row in subset.iterrows():
            rows.append(
                [
                    species,
                    row["variant"],
                    row["model"],
                    f2(row["threshold"]),
                    f3(row["pr_auc"]),
                    f3(row["brier"]),
                    f3(row["f1"]),
                    f3(row["precision"]),
                    f3(row["recall"]),
                ]
            )
    add_table(
        doc,
        ["物种", "版本", "模型", "阈值", "PR-AUC", "Brier", "F1", "精确率", "召回率"],
        rows,
        widths=[0.6, 0.58, 1.55, 0.5, 0.62, 0.55, 0.55, 0.6, 0.6],
        font_size=7.4,
    )
    add_caption(doc, "表 4-3  改进前后验证集表现")
    add_figure(doc, "fig_04_improvement.png", "图 5  改进前后验证集 PR-AUC 与 F1")

    add_body(
        doc,
        "红耳鹎只调整阈值，从 0.5 改为 0.51，PR-AUC、ROC-AUC 和 Brier 不变，"
        "F1 从 0.784 提高到 0.798，精确率从 0.651 提高到 0.670，召回率保持"
        "0.986。白鹡鸰阈值从 0.5 改为 0.46，F1 从 0.648 提高到 0.689，"
        "召回率从 0.642 提高到 0.774，代价是精确率从 0.654 降到 0.621。"
        "这两个改动没有改变模型排序，只是改变了“多高概率才算出现”的判定线。"
    )
    add_body(
        doc,
        "池鹭的软投票把 PR-AUC 从 0.278 提高到 0.328，Brier 从 0.238 降到"
        "0.217，说明排序和概率校准都有改善；但验证集 F1 从 0.412 降到 0.384。"
        "原因是阈值降到 0.38 后，召回率从 0.538 提高到 0.731，精确率从 0.333"
        "降到 0.260，漏报减少但误报增加。对“筛查式”地图，这种取舍可以接受；"
        "如果用于展示单点结论，则应使用初始逻辑回归或提高阈值。最终仍保留"
        "软投票作为池鹭地图模型，但在报告中明确它是高召回、低精确的辅助图层。"
    )
    add_body(
        doc,
        "改进后仍需正视一个事实：阈值和集成只能改变排序的使用方式，不能创造"
        "新的环境信息。池鹭的相邻冬季案例仍然难以区分，白鹡鸰的夏季漏报也"
        "没有因为阈值调整而消失。这为下一步改进指明了方向，而不是用指标掩盖"
        "问题。"
    )


def add_stability_section(doc: Document, stability_summary: pd.DataFrame, bootstrap_valid: pd.DataFrame, final_metrics: pd.DataFrame, bootstrap_test: pd.DataFrame) -> None:
    add_heading(doc, "5 稳定性检验与最终测试", 1)
    add_heading(doc, "5.1 随机种子稳定性", 2)
    add_body(
        doc,
        "对每种方案换 10 个随机种子重新训练，观察验证集 PR-AUC 的均值与标准差。"
        "逻辑回归本身是确定性的，种子变化不会改变结果；随机森林和极端随机树"
        "会因抽样不同产生波动，因此这项检验主要反映树模型的稳定性。"
    )
    rows = []
    for species in SPECIES:
        for scheme_name in ("env", "env_effort"):
            row = stability_summary[
                (stability_summary["species"] == species)
                & (stability_summary["scheme"] == scheme_name)
            ].iloc[0]
            rows.append(
                [
                    species,
                    SCHEME_LABELS[scheme_name],
                    f"{row['pr_auc_mean']:.3f} ± {row['pr_auc_std']:.3f}",
                    f"{row['roc_auc_mean']:.3f} ± {row['roc_auc_std']:.3f}",
                    f"{row['brier_mean']:.3f} ± {row['brier_std']:.3f}",
                    f"{row['f1_mean']:.3f} ± {row['f1_std']:.3f}",
                ]
            )
    add_table(
        doc,
        ["物种", "方案", "PR-AUC（均值±标准差）", "ROC-AUC", "Brier", "F1"],
        rows,
        widths=[0.65, 1.55, 1.35, 1.1, 0.95, 0.95],
        font_size=7.9,
    )
    add_caption(doc, "表 5-1  10 个随机种子下的验证集稳定性")
    add_figure(doc, "fig_05_stability.png", "图 6  不同随机种子下的验证集 PR-AUC")

    add_body(
        doc,
        "红耳鹎环境时空方案的 PR-AUC 为 0.713±0.019，观测努力方案为"
        "0.891±0.005；白鹡鸰分别为 0.710±0.011 和 0.848±0.007；池鹭"
        "逻辑回归没有种子波动。所有种子里“环境+努力”都高于“环境时空”，"
        "方案排序稳定；但池鹭的绝对水平低，不能因为标准差为 0 就认为它可靠，"
        "确定性模型的偏差不会通过换种子暴露。"
    )

    add_heading(doc, "5.2 验证集 Bootstrap 区间", 2)
    add_body(
        doc,
        "对验证集做 500 次有放回重抽样，得到入选地图模型的 95% 区间。"
        "区间宽度反映验证样本量带来的不确定性，尤其是阳性样本较少时。"
    )
    rows = []
    for species in SPECIES:
        subset = bootstrap_valid[bootstrap_valid["species"] == species]
        values = {}
        for metric in ("pr_auc", "roc_auc", "brier", "f1"):
            row = subset[subset["metric"] == metric].iloc[0]
            values[metric] = ci_text(row["mean"], row["lower"], row["upper"])
        rows.append([species, values["pr_auc"], values["roc_auc"], values["brier"], values["f1"]])
    add_table(
        doc,
        ["物种", "PR-AUC [95% CI]", "ROC-AUC [95% CI]", "Brier [95% CI]", "F1 [95% CI]"],
        rows,
        widths=[0.65, 1.5, 1.5, 1.4, 1.4],
        font_size=7.8,
    )
    add_caption(doc, "表 5-2  验证集 Bootstrap 95% 区间（地图模型）")

    add_body(
        doc,
        "红耳鹎验证集 PR-AUC 0.752，区间 [0.643, 0.850]；白鹡鸰 0.722，"
        "区间 [0.590, 0.833]；池鹭 0.345，区间 [0.203, 0.506]。池鹭区间"
        "最宽，与其验证集只有 26 个阳性样本一致。区间重叠提醒我们：三个物种"
        "之间的指标差异并不都统计显著，报告应强调不确定性，而不是只排名。"
    )

    add_heading(doc, "5.3 2025 年最终测试", 2)
    add_body(
        doc,
        "最终方案确定后，用训练集+验证集重新拟合，在 2025 年测试集上评估一次。"
        "地图模型使用环境时空特征，调查条件模型使用环境+观测努力；两者的"
        "阈值均来自验证集，测试集不参与任何选择。"
    )
    rows = []
    for species in SPECIES:
        row = final_metrics[
            (final_metrics["species"] == species)
            & (final_metrics["use_case"] == "地图模型")
        ].iloc[0]
        ci_rows = bootstrap_test[
            (bootstrap_test["species"] == species)
            & (bootstrap_test["use_case"] == "地图模型")
        ]
        ci = {r["metric"]: r for _, r in ci_rows.iterrows()}
        rows.append(
            [
                species,
                f2(row["threshold"]),
                f"{row['pr_auc']:.3f} [{ci['pr_auc']['lower']:.3f}, {ci['pr_auc']['upper']:.3f}]",
                f"{row['roc_auc']:.3f} [{ci['roc_auc']['lower']:.3f}, {ci['roc_auc']['upper']:.3f}]",
                f"{row['brier']:.3f} [{ci['brier']['lower']:.3f}, {ci['brier']['upper']:.3f}]",
                f"{row['f1']:.3f} [{ci['f1']['lower']:.3f}, {ci['f1']['upper']:.3f}]",
            ]
        )
    add_table(
        doc,
        ["物种", "阈值", "PR-AUC [95% CI]", "ROC-AUC [95% CI]", "Brier [95% CI]", "F1 [95% CI]"],
        rows,
        widths=[0.65, 0.5, 1.35, 1.35, 1.3, 1.3],
        font_size=7.6,
    )
    add_caption(doc, "表 5-3  2025 年最终测试：地图模型")

    rows = []
    for species in SPECIES:
        row = final_metrics[
            (final_metrics["species"] == species)
            & (final_metrics["use_case"] == "调查条件模型")
        ].iloc[0]
        rows.append(
            [
                species,
                f3(row["pr_auc"]),
                f3(row["roc_auc"]),
                f3(row["brier"]),
                f3(row["f1"]),
                f3(row["precision"]),
                f3(row["recall"]),
            ]
        )
    add_table(
        doc,
        ["物种", "PR-AUC", "ROC-AUC", "Brier", "F1", "精确率", "召回率"],
        rows,
        widths=[0.65, 0.8, 0.8, 0.7, 0.7, 0.7, 0.7],
        font_size=7.9,
    )
    add_caption(doc, "表 5-4  2025 年最终测试：调查条件模型（环境+观测努力）")

    add_body(
        doc,
        "地图模型在测试集上的 PR-AUC 为红耳鹎 0.782、池鹭 0.458、白鹡鸰"
        "0.560。红耳鹎从验证集 0.752 到测试集 0.782，表现稳定；池鹭从"
        "0.345 升到 0.458，但验证区间很宽，不能据此认为模型突然变好；"
        "白鹡鸰从 0.722 降到 0.560，是三个物种中最明显的时间漂移，说明"
        "2024 年学到的季节/天气关系在 2025 年没有完全保持。"
    )
    add_body(
        doc,
        "调查条件模型的测试 PR-AUC 为 0.922、0.698、0.768，明显高于地图"
        "模型，但这是“已知调查强度”条件下的结果，不能用于未调查网格。"
        "它更适合回答“在同样调查强度下，哪些清单更可能记录到目标物种”，"
        "或者用于调查质量评估，而不是直接生成城市观鸟地图。"
    )

    add_heading(doc, "5.4 最终模型与适用边界", 2)
    add_body(
        doc,
        "最终保留六个模型：三个地图模型和三个调查条件模型。地图模型分别"
        "为红耳鹎随机森林、池鹭三模型软投票、白鹡鸰极端随机树；调查条件"
        "模型分别为随机森林、逻辑回归、极端随机树。模型文件和元数据保存在"
        "models/guide3/，可通过 joblib 直接加载。"
    )
    add_bullet(doc, "红耳鹎地图模型：相对最可靠，适合做城市尺度出现风险排序；概率绝对值仍受调查覆盖影响。")
    add_bullet(doc, "池鹭地图模型：阳性样本少、精确率低，适合高召回筛查，不适合单点结论。")
    add_bullet(doc, "白鹡鸰地图模型：验证集表现尚可，但 2025 年明显下降，使用时必须标注时间外推风险。")
    add_bullet(doc, "调查条件模型：只用于已有清单的解释和调查质量分析，不能外推到未调查网格。")

    add_heading(doc, "5.5 局限与下一步", 2)
    add_body(
        doc,
        "本实验的标签是“清单是否记录”，不是“真实占据”。漏记、观察时长、"
        "调查者经验和清单长度都会影响 0 的含义；普通二分类模型无法区分"
        "“真的不在”和“在但没看到”。下一步更适合使用 occupancy 模型，"
        "把检测概率和占据概率分开建模。"
    )
    add_body(
        doc,
        "空间特征只有经纬度和天气，没有水体距离、土地利用、NDVI、公园边界"
        "等能区分微生境的变量。池鹭是水鸟，缺少水体特征尤其致命；白鹡鸰的"
        "夏秋差异也可能与河岸、裸地和城市硬化地面有关。下一步应优先补充这些"
        "空间图层，而不是继续增加同类清单。"
    )
    add_body(
        doc,
        "时间上只按年份切分一次，2025 年测试集只有一年，无法判断年际波动。"
        "更严格的做法是滚动时间验证（例如 2021—2022 训练、2023 验证、"
        "2024—2025 测试），并报告每年的指标。池鹭还应增加阳性样本，或采用"
        "分层贝叶斯方法共享三个物种的季节信息。"
    )


def add_reproduction_section(doc: Document) -> None:
    add_heading(doc, "6 复现说明与仓库", 1)
    add_body(
        doc,
        "本实验的所有随机种子、参数、划分和输出文件都可以复现。运行环境为"
        "Python 3，主要依赖 pandas、numpy、scikit-learn、matplotlib、joblib"
        "和 python-docx。"
    )
    add_body(doc, "复现命令：", bold=True)
    for command in (
        "python -m pip install -r requirements.txt",
        "python -m src.modeling",
        "python -m src.make_modeling_report",
    ):
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.left_indent = Pt(18)
        run = paragraph.add_run(command)
        run.font.name = "Consolas"
        run.font.size = Pt(9.5)

    add_body(
        doc,
        "主要输出包括 reports/modeling/model_comparison.csv（模型比较）、"
        "tuning_results.csv（调参网格）、data_scheme_comparison.csv（数据方案）、"
        "improvement_comparison.csv（改进前后）、stability_seed.csv（种子稳定性）、"
        "bootstrap_validation.csv 和 bootstrap_test.csv（Bootstrap 区间）、"
        "case_studies.csv（案例）以及 final_test_metrics.csv（最终测试）。"
        "模型文件在 models/guide3/，元数据在 model_metadata.json。"
    )
    add_body(
        doc,
        f"代码仓库：{REPO_URL}。仓库中包含数据说明、运行说明、建模脚本、"
        "实验输出、模型文件和本报告；2025 年测试集只在最终测试中使用。"
    )
    add_heading(doc, "附录：报告与结果文件对应关系", 2)
    rows = [
        ["表 1-1", "data/processed/datasets/final_dataset.csv"],
        ["表 2-2—2-4、图 1", "reports/modeling/model_comparison.csv"],
        ["表 2-5、图 2", "reports/modeling/tuning_results.csv"],
        ["表 3-1、图 3", "reports/modeling/data_scheme_comparison.csv；learning_curve.csv"],
        ["表 4-1、图 4", "reports/modeling/subgroup_analysis.csv"],
        ["表 4-2", "reports/modeling/case_studies.csv"],
        ["表 4-3、图 5", "reports/modeling/improvement_comparison.csv"],
        ["表 5-1、图 6", "reports/modeling/stability_summary.csv；stability_seed.csv"],
        ["表 5-2、5-3", "reports/modeling/bootstrap_validation.csv；bootstrap_test.csv"],
        ["表 5-4", "reports/modeling/final_test_metrics.csv"],
    ]
    add_table(
        doc,
        ["报告位置", "对应文件"],
        rows,
        widths=[1.4, 5.0],
        font_size=8.2,
    )
    add_caption(doc, "表 A-1  报告图表与结果文件对应关系")


def main() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    comparison = read_csv("model_comparison.csv")
    tuning = read_csv("tuning_results.csv")
    scheme = read_csv("data_scheme_comparison.csv")
    curve = read_csv("learning_curve.csv")
    improvement = read_csv("improvement_comparison.csv")
    subgroup = read_csv("subgroup_analysis.csv")
    cases = read_csv("case_studies.csv")
    stability_summary = read_csv("stability_summary.csv")
    bootstrap_valid = read_csv("bootstrap_validation.csv")
    bootstrap_test = read_csv("bootstrap_test.csv")
    final_metrics = read_csv("final_test_metrics.csv")

    doc = configure_document()
    add_title_page(doc)
    add_abstract(doc)
    add_task_section(doc, summary)
    add_model_section(doc, comparison, tuning)
    add_scheme_section(doc, scheme, curve)
    add_case_section(doc, subgroup, improvement, cases)
    add_stability_section(doc, stability_summary, bootstrap_valid, final_metrics, bootstrap_test)
    add_reproduction_section(doc)

    out_path = DOCS / "建模实验报告.docx"
    doc.save(out_path)
    print(f"报告已生成: {out_path}")
    print(f"大小: {out_path.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
