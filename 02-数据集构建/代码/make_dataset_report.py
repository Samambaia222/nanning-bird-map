"""Generate the DOCX dataset report required by Guide 2."""

from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

import sys as _sys
from pathlib import Path as _Path

# 采集阶段的公共模块（config.py、http_client.py）放在 01-选题与采集/代码
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2] / "01-选题与采集" / "代码"))

from config import ROOT, TARGET_SPECIES

LOGGER = logging.getLogger(__name__)
REPORTS_DIR = ROOT / "reports"
DOCS_DIR = ROOT / "docs"
REPORT_PATH = REPORTS_DIR / "数据集报告.docx"
REPO_URL = "https://github.com/Samambaia222/nanning-bird-map"
FONT_CN = "Noto Sans CJK SC"
FONT_EN = "Calibri"


def set_run_font(run, size: float = 10.5, bold: bool = False, color: str | None = None) -> None:
    run.font.name = FONT_EN
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), FONT_CN)


def set_cell_text(cell, text: str, size: float = 9, bold: bool = False) -> None:
    cell.text = ""
    paragraph = cell.paragraphs[0]
    run = paragraph.add_run(str(text))
    set_run_font(run, size=size, bold=bold)


def add_heading(doc: Document, text: str, level: int = 1) -> None:
    heading = doc.add_heading(level=level)
    run = heading.add_run(text)
    set_run_font(run, size={1: 14, 2: 12, 3: 11}.get(level, 11), bold=True, color="1F3864")


def add_para(doc: Document, text: str, size: float = 10.5, bold: bool = False) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(4)
    paragraph.paragraph_format.line_spacing = 1.25
    run = paragraph.add_run(text)
    set_run_font(run, size=size, bold=bold)


def add_bullet(doc: Document, text: str, size: float = 10.5) -> None:
    paragraph = doc.add_paragraph(style="List Bullet")
    paragraph.paragraph_format.space_after = Pt(2)
    run = paragraph.add_run(text)
    set_run_font(run, size=size)


def add_table(doc: Document, headers: list[str], rows: list[list[str]], widths: list[float] | None = None, font_size: float = 8.5) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    header_row = table.rows[0]._tr
    header_props = header_row.get_or_add_trPr()
    repeat_header = OxmlElement("w:tblHeader")
    repeat_header.set(qn("w:val"), "true")
    header_props.append(repeat_header)
    for index, header in enumerate(headers):
        set_cell_text(table.rows[0].cells[index], header, size=font_size, bold=True)
        shade = table.rows[0].cells[index]._tc.get_or_add_tcPr()
        shd = shade.makeelement(qn("w:shd"), {})
        shd.set(qn("w:fill"), "D9E2F3")
        shade.append(shd)
    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            set_cell_text(cells[index], value, size=font_size)
    if widths:
        for row in table.rows:
            for index, width in enumerate(widths):
                row.cells[index].width = Inches(width)
    doc.add_paragraph()


def add_figure(doc: Document, path: Path, caption: str) -> None:
    if not path.exists():
        return
    doc.add_picture(str(path), width=Inches(6.2))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(caption)
    set_run_font(run, size=8.5, color="666666")


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    audit = load_json(REPORTS_DIR / "audit_metrics.json")
    selection = load_json(REPORTS_DIR / "final_dataset_selection.json")
    findings = load_json(REPORTS_DIR / "eda_findings.json")
    sample = load_json(REPORTS_DIR / "integration_sample.json")
    candidates = pd.read_csv(REPORTS_DIR / "candidate_summary.csv")
    fields = pd.read_csv(REPORTS_DIR / "field_dictionary.csv")
    examples = pd.read_csv(REPORTS_DIR / "cleaning_examples.csv")

    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.8)
    section.bottom_margin = Inches(0.8)
    section.left_margin = Inches(0.85)
    section.right_margin = Inches(0.85)
    normal = doc.styles["Normal"]
    normal.font.name = FONT_EN
    normal.font.size = Pt(10.5)
    normal._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), FONT_CN)

    # Cover
    for text, size, color in [
        ("《机器学习项目实战》", 16, "1F3864"),
        ("数据集报告", 24, "1F3864"),
        ("南宁城市观鸟地图", 18, "2E6F95"),
        ("——基于 eBird 清单的城市鸟类出现概率预测", 11, "666666"),
    ]:
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(text)
        set_run_font(run, size=size, bold=True, color=color)

    doc.add_paragraph()
    info_rows = [
        ["姓    名", "董沐瑶"],
        ["学    号", "2415070140"],
        ["专业/班级", "24计本班"],
        ["课程名称", "机器学习项目实战"],
        ["代码仓库", REPO_URL],
        ["日    期", "2026 年 12 月"],
    ]
    info = doc.add_table(rows=0, cols=2)
    info.style = "Table Grid"
    info.alignment = WD_TABLE_ALIGNMENT.CENTER
    for label, value in info_rows:
        cells = info.add_row().cells
        set_cell_text(cells[0], label, size=9.5, bold=True)
        set_cell_text(cells[1], value, size=9.5 if label != "代码仓库" else 8.5)
        cells[0].width = Inches(1.5)
        cells[1].width = Inches(4.6)
    doc.add_page_break()

    add_heading(doc, "一、数据质量与整合", 1)
    add_para(
        doc,
        "本项目沿用指南一确定的题目：以南宁市为研究区，预测红耳鹎、池鹭、白鹡鸰在一次观鸟清单中的出现概率。"
        "本阶段完成原始数据盘点、质量检查、多源整合、探索性分析和候选数据集比较。",
    )

    add_heading(doc, "1.1 数据源盘点", 2)
    add_para(doc, "表 1 汇总三个实际进入本阶段的数据源。主数据为 eBird 清单，天气与 iNaturalist 作为补充和核验。")
    source_rows = [
        [
            "eBird Observation Dataset（经 GBIF）",
            f"{audit.get('raw_occurrences', 0):,} 条 occurrence；{audit.get('unique_event_ids_raw', 0):,} 个 eventID",
            f"{str(audit.get('cleaned_date_min', ''))[:10]} 至 {str(audit.get('cleaned_date_max', ''))[:10]}",
            "eventID、日期、时间、经纬度、物种、个体数",
            "构造清单级标签与观测努力特征",
        ],
        [
            "iNaturalist",
            f"{audit.get('inat_rows', 0):,} 条研究级鸟类观测",
            f"{str(audit.get('inat_date_min', ''))[:10]} 至 {str(audit.get('inat_date_max', ''))[:10]}",
            "observation_id、日期、经纬度、物种名",
            "独立覆盖核验；按网格提供补充信息",
        ],
        [
            "Open-Meteo Historical Weather",
            f"{audit.get('weather_days', 0):,} 天",
            f"{str(audit.get('weather_date_min', ''))[:10]} 至 {str(audit.get('weather_date_max', ''))[:10]}",
            "最高/最低温、降水、风速、湿度",
            "按日期合并天气特征",
        ],
    ]
    add_table(
        doc,
        ["数据源", "记录数量", "覆盖范围", "关键字段", "用途"],
        source_rows,
        widths=[1.25, 1.35, 1.15, 2.3, 1.25],
        font_size=8,
    )

    add_heading(doc, "1.2 质量检查与清洗", 2)
    add_para(
        doc,
        "检查规则包括：关键字段完整性、GBIF 记录重复、日期与坐标合法性、个体数范围、物种名是否为空，"
        "以及清单是否至少包含两个物种。处理依据是：无法定位或无法归入物种的记录不能参与标签构造；"
        "低努力清单不能提供可靠负样本。",
    )
    quality_rows = [
        ["日期无法解析或不在 2010–2025", str(audit.get("invalid_date", 0)), "删除该 occurrence", "不能确定时间归属"],
        ["经纬度缺失或超出南宁缓冲区", str(audit.get("invalid_coordinate", 0)), "删除该 occurrence", "空间特征与网格匹配失效"],
        ["个体数 <0 或 >10000", str(audit.get("invalid_individual_count", 0)), "按 0 计入个体数", "保留清单，避免极端值放大"],
        ["物种名为空", str(audit.get("missing_species", 0)), "删除该 occurrence", "无法构造物种标签"],
        ["同一 gbifID 重复", str(audit.get("duplicate_gbif_ids", 0)), "去重保留一条", "同一记录重复抓取"],
        ["单物种清单", str(audit.get("checklists_one_species", 0)), "从基础数据中删除", "不能把“未记录”当作可靠负样本"],
        ["天气未匹配", str(audit.get("checklists_base", 0) - audit.get("weather_matched_checklists", 0)), "左连接保留，天气置空", "避免因天气缺失丢掉标签"],
        ["iNaturalist 未匹配", str(audit.get("checklists_base", 0) - audit.get("inat_matched_checklists", 0)), "保留并标记为 0", "第二数据源只做覆盖核验"],
    ]
    add_table(doc, ["检查规则", "受影响记录", "处理方式", "依据"], quality_rows, widths=[2.3, 1.0, 1.7, 2.3], font_size=8)
    add_para(
        doc,
        "本次全量数据中，日期、坐标、重复 gbifID 和个体数异常均为 0；主要质量问题是 "
        f"{audit.get('missing_species', 0)} 条记录缺少物种名，以及 {audit.get('checklists_one_species', 0)} 个单物种清单。"
        "这说明当前数据的主要风险不是字段格式，而是“未记录物种”能否作为负样本。",
    )

    add_heading(doc, "1.3 处理前后样例", 2)
    add_para(doc, "表 3 展示实际记录的处理前后变化；完整样例见仓库 reports/cleaning_examples.csv。")
    example_rows = []
    for _, row in examples.head(6).iterrows():
        example_rows.append([str(row["issue"]), str(row["raw_record"]), str(row["action"]), str(row["detail"])])
    add_table(doc, ["问题", "原始记录", "处理", "说明"], example_rows, widths=[1.3, 3.4, 1.0, 1.6], font_size=7.5)

    add_heading(doc, "1.4 多源整合与核查", 2)
    add_para(
        doc,
        "整合规则：eBird 以 eventID 聚合为“一次清单一行”；天气以日期为键左连接；"
        "iNaturalist 以 0.01° 网格为键聚合，提供同网格记录数与物种数。"
        f"天气匹配 {audit.get('weather_matched_checklists', 0):,}/{audit.get('checklists_base', 0):,}"
        f"（{audit.get('weather_match_rate', 0):.1%}）；"
        f"iNaturalist 网格匹配 {audit.get('inat_matched_checklists', 0):,}/{audit.get('checklists_base', 0):,}"
        f"（{audit.get('inat_match_rate', 0):.1%}）。"
        "合并后行数等于清单数，没有因一对多匹配重复生成样本。",
    )
    if sample:
        integrated = sample.get("integrated_checklist", {})
        raw_records = sample.get("raw_occurrences", [])
        add_para(
            doc,
            f"以 event_id={sample.get('event_id')} 为例：原始记录 {len(raw_records)} 条，"
            f"聚合后物种数为 {integrated.get('n_species')}，物种列表为 {integrated.get('species_list')}；"
            f"合并天气最高温 {integrated.get('temp_max')}°C、降水 {integrated.get('precip')} mm；"
            f"同网格 iNaturalist 记录 {integrated.get('inat_records_in_grid')} 条。",
        )
        raw_rows = [
            [
                str(item.get("gbif_id")),
                str(item.get("species")),
                str(item.get("individual_count")),
                str(item.get("event_date")),
                f"{item.get('lat')}, {item.get('lon')}",
            ]
            for item in raw_records[:6]
        ]
        add_table(doc, ["gbifID", "species", "个体数", "日期", "经纬度"], raw_rows, widths=[1.4, 2.2, 0.8, 1.1, 1.4], font_size=7.5)

    add_heading(doc, "二、探索性数据分析", 1)
    add_para(doc, "围绕目标物种出现概率任务，提出并回答以下 7 个问题。完整图表见仓库 reports/figures/。")
    for index, finding in enumerate(findings, start=1):
        add_heading(doc, finding.get("question", f"Q{index}"), 2)
        add_para(doc, finding.get("answer", ""))
        add_figure(doc, REPORTS_DIR / finding.get("evidence", "").split("；")[0].replace("图：", ""), f"图 {index}")
        add_para(doc, "对数据集设计的启示：" + finding.get("design_implication", ""))

    add_heading(doc, "三、候选方案比较", 1)
    add_para(
        doc,
        "围绕同一任务构造 6 套候选数据集，差异来自时间范围、观测努力过滤、第二数据源覆盖、"
        "空间稀疏网格过滤以及是否保留观测努力字段。表 5 汇总各方案。",
    )
    candidate_rows = []
    for _, row in candidates.iterrows():
        distribution = " / ".join(
            f"{cn} {row.get(f'positive_rate_{cn}', 0):.1%}" for cn in TARGET_SPECIES.values()
        )
        candidate_rows.append(
            [
                str(row["dataset"]),
                str(row["note"]),
                str(row["design_basis"]),
                f"{int(row['n_rows']):,}",
                f"{int(row['year_min'])}–{int(row['year_max'])}",
                f"{int(row['n_grid_cells'])}",
                distribution,
                "是" if int(row["has_effort_features"]) else "否",
            ]
        )
    add_table(
        doc,
        ["数据集", "调整内容", "设计依据", "样本数", "年份", "网格数", "目标分布", "努力字段"],
        candidate_rows,
        widths=[1.15, 1.75, 1.6, 0.65, 0.65, 0.55, 1.25, 0.55],
        font_size=7.2,
    )
    add_para(
        doc,
        f"最终选择 {selection.get('final_dataset', 'A_all')}：{selection.get('reason', '')} "
        f"该数据集共 {selection.get('n_rows', 0):,} 条清单、{selection.get('n_columns', 0)} 个字段。",
    )

    add_heading(doc, "四、最终数据集说明", 1)
    add_para(
        doc,
        "最终数据集以 CSV 保存，编码为 UTF-8。清单级数据位于 data/processed/datasets/final_dataset.csv，"
        "数据划分记录位于 data/processed/datasets/split_assignments.csv，字段说明位于 reports/field_dictionary.csv。",
    )
    split_counts = selection.get("split_counts", {})
    split_rates = selection.get("split_positive_rates", {})
    split_rows = []
    for split in ["train", "valid", "test"]:
        rates = split_rates.get(split, {})
        split_rows.append(
            [
                split,
                str(split_counts.get(split, 0)),
                " / ".join(f"{cn} {rates.get(cn, 0):.1%}" for cn in TARGET_SPECIES.values()),
            ]
        )
    add_table(doc, ["划分", "清单数", "目标物种正例率"], split_rows, widths=[1.2, 1.2, 4.5], font_size=9)

    add_para(doc, "字段说明如下（与 reports/field_dictionary.csv 一致）：")
    field_rows = [
        [str(row["field"]), str(row["type"]), str(row["description"]), str(row["source"])]
        for _, row in fields.iterrows()
    ]
    add_table(doc, ["字段", "类型", "含义", "来源"], field_rows, widths=[1.6, 0.8, 3.2, 1.2], font_size=7.3)

    add_heading(doc, "4.1 如何生成和读取", 2)
    add_para(doc, "在仓库根目录依次运行：")
    for command in [
        "python -m src.collect_ebird_gbif --max-pages 0",
        "python -m src.collect_inaturalist --max-pages 0",
        "python -m src.collect_weather_city",
        "python -m src.build_analysis_dataset",
        "python -m src.make_candidates --final A_all",
        "python -m src.eda",
        "python -m src.make_dataset_report",
    ]:
        paragraph = doc.add_paragraph()
        run = paragraph.add_run(command)
        set_run_font(run, size=8.5)
        run.font.name = "Consolas"

    add_para(doc, "读取最终数据集：")
    paragraph = doc.add_paragraph()
    run = paragraph.add_run(
        'import pandas as pd\n'
        'df = pd.read_csv("data/processed/datasets/final_dataset.csv")\n'
        'split = pd.read_csv("data/processed/datasets/split_assignments.csv")\n'
        'print(df.shape, split["split"].value_counts())'
    )
    set_run_font(run, size=8.5)
    run.font.name = "Consolas"

    add_heading(doc, "4.2 数据限制", 2)
    add_bullet(doc, "eBird 清单只记录“观察到”的物种，未记录不等于绝对缺席；本项目用清单物种数≥2 降低伪缺席风险。")
    add_bullet(doc, "iNaturalist 在研究区只有少量研究级记录，因此只用于网格覆盖核验和敏感性分析，不作为主标签。")
    add_bullet(doc, "天气为南宁市单点日尺度数据，不能刻画清单所在公园的微气候；后续可加入 OSM 生境和多点天气。")
    add_bullet(doc, "eBird 地点字段多为地点代码，报告中的空间分析统一使用 0.01° 网格，而不是公园名称。")

    add_heading(doc, "附录：代码仓库", 1)
    add_para(doc, REPO_URL)
    add_para(doc, "仓库包含采集脚本、清洗与整合脚本、候选数据集生成脚本、EDA 脚本、报告生成脚本和 README 运行说明。")

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(REPORT_PATH)
    shutil.copyfile(REPORT_PATH, DOCS_DIR / "数据集报告.docx")
    LOGGER.info("Saved report to %s", REPORT_PATH)


if __name__ == "__main__":
    main()
