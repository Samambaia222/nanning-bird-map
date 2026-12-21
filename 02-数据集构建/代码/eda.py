"""Exploratory data analysis and figures for the dataset report."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import sys as _sys
from pathlib import Path as _Path

# 采集阶段的公共模块（config.py、http_client.py）放在 01-选题与采集/代码
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2] / "01-选题与采集" / "代码"))

from config import PROCESSED_DIR, TARGET_SPECIES

LOGGER = logging.getLogger(__name__)
REPORTS_DIR = Path(__file__).resolve().parents[2] / "reports"
FIG_DIR = REPORTS_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = [
    "Noto Sans CJK SC",
    "WenQuanYi Zen Hei",
    "SimHei",
    "DejaVu Sans",
]
plt.rcParams["axes.unicode_minus"] = False
TARGET_COLORS = ["#2E6F95", "#D98E04", "#5B8C5A"]
TARGET_CN = list(TARGET_SPECIES.values())


def save(fig, name: str) -> str:
    path = FIG_DIR / name
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return str(path.relative_to(REPORTS_DIR))


def q1_year(df: pd.DataFrame) -> dict:
    yearly = df.groupby("year").size()
    recent_share = df[df["year"] >= 2023].shape[0] / len(df)
    min_year = int(yearly.index.min())
    early_count = int(df[df["year"] <= min_year + 1].shape[0])
    fig, ax1 = plt.subplots(figsize=(8, 4.2))
    ax1.bar(yearly.index.astype(str), yearly.values, color="#8FB8D8")
    ax1.set_xlabel("年份")
    ax1.set_ylabel("清单数")
    ax1.tick_params(axis="x", rotation=45)
    ax2 = ax1.twinx()
    for cn, color in zip(TARGET_CN, TARGET_COLORS):
        rate = df.groupby("year")[f"y_{cn}"].mean() * 100
        ax2.plot(rate.index.astype(str), rate.values, marker="o", ms=2, label=cn, color=color)
    ax2.set_ylabel("出现率（%）")
    ax2.legend(loc="upper left", fontsize=7)
    ax1.set_title("各年观鸟清单数量与目标物种出现率")
    fig_path = save(fig, "fig_01_year_counts.png")
    return {
        "question": "Q1：各年样本量是否均衡？目标物种出现率是否随时间变化？",
        "answer": (
            f"2023 年及以后的清单占 {recent_share:.1%}；"
            f"最早年份 {min_year}，最晚 {int(yearly.index.max())}，"
            f"{min_year}–{min_year + 1} 年仅 {early_count} 条，早期出现率波动大。"
        ),
        "evidence": f"图：{fig_path}；按年统计清单数与三个物种的出现率。",
        "design_implication": "近年记录占绝对多数，候选数据集 B 限制为 2023 年以后，减少早期采样制度变化。",
    }


def q2_month(df: pd.DataFrame) -> dict:
    monthly_counts = df.groupby("month").size()
    fig, ax1 = plt.subplots(figsize=(8, 4.2))
    ax1.bar(monthly_counts.index.astype(str), monthly_counts.values, color="#C9D8C5")
    ax1.set_xlabel("月份")
    ax1.set_ylabel("清单数")
    ax2 = ax1.twinx()
    for cn, color in zip(TARGET_CN, TARGET_COLORS):
        rate = df.groupby("month")[f"y_{cn}"].mean() * 100
        ax2.plot(rate.index.astype(str), rate.values, marker="o", ms=3, label=cn, color=color)
    ax2.set_ylabel("出现率（%）")
    ax2.legend(loc="upper right", fontsize=7)
    ax1.set_title("清单数量的月份分布与目标物种出现率")
    fig_path = save(fig, "fig_02_month_pattern.png")
    peak_month = int(monthly_counts.idxmax())
    return {
        "question": "Q2：观鸟活动与目标物种出现率是否有明显季节差异？",
        "answer": f"清单数量最多的月份是 {peak_month} 月；三个物种的出现率随月份有明显起伏。",
        "evidence": f"图：{fig_path}；按月统计清单数与物种出现率。",
        "design_implication": "时间特征保留 month/week，并采用按年份切分而非随机切分，避免同季节信息泄漏。",
    }


def q3_effort(df: pd.DataFrame) -> dict:
    bins = [2, 3, 6, 11, 21, 51, 10000]
    labels = ["2", "3-5", "6-10", "11-20", "21-50", "50+"]
    effort = pd.cut(df["n_species"], bins=bins, labels=labels, right=False)
    rates = df.groupby(effort, observed=True)[[f"y_{cn}" for cn in TARGET_CN]].mean() * 100
    fig, ax = plt.subplots(figsize=(8, 4.2))
    x = range(len(rates.index))
    width = 0.25
    for i, (cn, color) in enumerate(zip(TARGET_CN, TARGET_COLORS)):
        ax.bar([v + (i - 1) * width for v in x], rates[f"y_{cn}"], width=width, label=cn, color=color)
    ax.set_xticks(list(x))
    ax.set_xticklabels(rates.index.astype(str))
    ax.set_xlabel("清单物种数分组")
    ax.set_ylabel("出现率（%）")
    ax.set_title("观测努力与目标物种出现率")
    ax.legend(fontsize=8)
    fig_path = save(fig, "fig_03_effort_bias.png")
    low = rates.iloc[0].mean()
    high = rates.iloc[-1].mean()
    return {
        "question": "Q3：观测努力较低的清单，目标物种出现率是否被系统性低估？",
        "answer": f"低努力组（2 种）平均出现率 {low:.1f}%，高努力组（50+ 种）为 {high:.1f}%。",
        "evidence": f"图：{fig_path}；按清单物种数分组统计三个物种出现率。",
        "design_implication": "候选数据集 C 加入 n_species≥5、n_individuals≥5 的核心努力过滤；候选 E 则移除努力字段模拟部署。",
    }


def q4_space(df: pd.DataFrame) -> dict:
    grid_counts = df["grid_id"].value_counts()
    top_share = grid_counts.iloc[0] / len(df)
    fig, ax = plt.subplots(figsize=(7, 5.2))
    sizes = df.groupby("grid_id")["event_id"].transform("count")
    scatter = ax.scatter(
        df["lon"],
        df["lat"],
        c=sizes,
        cmap="viridis",
        s=10,
        alpha=0.65,
        norm=matplotlib.colors.LogNorm(),
    )
    ax.set_xlabel("经度")
    ax.set_ylabel("纬度")
    ax.set_title("清单空间分布（颜色越亮表示同网格清单越多）")
    fig.colorbar(scatter, ax=ax, label="同网格清单数")
    fig_path = save(fig, "fig_04_spatial_coverage.png")
    return {
        "question": "Q4：样本在空间上是否均匀覆盖南宁市？",
        "answer": (
            f"清单集中在 {df['grid_id'].nunique()} 个 0.01° 网格；"
            f"最热网格占全部清单的 {top_share:.1%}。"
        ),
        "evidence": f"图：{fig_path}；按 0.01° 网格统计清单密度。",
        "design_implication": "候选 F 只保留同网格至少 3 次清单的区域；后续评估采用空间分块，避免相邻点位泄漏。",
    }


def q5_weather(df: pd.DataFrame) -> dict:
    bins = [-5, 10, 15, 20, 25, 30, 35, 45]
    labels = ["<10", "10-15", "15-20", "20-25", "25-30", "30-35", "35+"]
    temp_bin = pd.cut(df["temp_max"], bins=bins, labels=labels, right=False)
    rates = df.groupby(temp_bin, observed=True)[[f"y_{cn}" for cn in TARGET_CN]].mean() * 100
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for cn, color in zip(TARGET_CN, TARGET_COLORS):
        ax.plot(rates.index.astype(str), rates[f"y_{cn}"], marker="o", label=cn, color=color)
    ax.set_xlabel("日最高气温（°C）")
    ax.set_ylabel("出现率（%）")
    ax.set_title("最高气温与目标物种出现率")
    ax.legend(fontsize=8)
    fig_path = save(fig, "fig_05_weather_temp.png")

    rain = df.groupby("is_rainy")[[f"y_{cn}" for cn in TARGET_CN]].mean() * 100
    dry_mean = rain.loc[0].mean() if 0 in rain.index else float("nan")
    wet_mean = rain.loc[1].mean() if 1 in rain.index else float("nan")
    return {
        "question": "Q5：天气是否与目标物种出现率相关？",
        "answer": (
            f"非降水日平均出现率 {dry_mean:.1f}%，降水日 {wet_mean:.1f}%；"
            "不同温度区间的出现率也有差异。"
        ),
        "evidence": f"图：{fig_path}；按最高气温分组统计出现率，并比较降水/非降水日。",
        "design_implication": "候选数据集保留温度、降水、湿度、风速和温差特征；天气缺失时用中位数填补。",
    }


def q6_inat(df: pd.DataFrame) -> dict:
    match_rate = (df["inat_records_in_grid"] > 0).mean() * 100
    fig, ax = plt.subplots(figsize=(6, 4.2))
    ax.bar(["有 iNaturalist 记录", "无 iNaturalist 记录"], [match_rate, 100 - match_rate], color=["#2E6F95", "#D9D9D9"])
    ax.set_ylabel("清单占比（%）")
    ax.set_title("eBird 清单网格的 iNaturalist 覆盖情况")
    fig_path = save(fig, "fig_06_inat_coverage.png")
    return {
        "question": "Q6：第二数据源 iNaturalist 能覆盖多少 eBird 清单网格？",
        "answer": f"{match_rate:.1f}% 的清单所在网格至少有一条 iNaturalist 记录。",
        "evidence": f"图：{fig_path}；按 0.01° 网格匹配 iNaturalist 记录。",
        "design_implication": "iNaturalist 更适合做覆盖核验与敏感性分析（候选 D），不作为主标签来源。",
    }


def q7_labels(df: pd.DataFrame) -> dict:
    counts = [int(df[f"y_{cn}"].sum()) for cn in TARGET_CN]
    rates = [df[f"y_{cn}"].mean() * 100 for cn in TARGET_CN]
    fig, ax = plt.subplots(figsize=(7, 4.2))
    bars = ax.bar(TARGET_CN, counts, color=TARGET_COLORS)
    ax.set_ylabel("正例清单数")
    ax.set_title("三个目标物种的正例数量")
    for bar, rate in zip(bars, rates):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), f"{rate:.1f}%", ha="center", va="bottom", fontsize=8)
    fig_path = save(fig, "fig_07_label_distribution.png")
    return {
        "question": "Q7：三个目标物种的标签分布是否均衡？",
        "answer": "；".join(f"{cn} {count} 条（{rate:.1f}%）" for cn, count, rate in zip(TARGET_CN, counts, rates)),
        "evidence": f"图：{fig_path}；正例数量与出现率。",
        "design_implication": "三个物种分别建模，使用 PR-AUC 与 Brier score，避免只看准确率。",
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    df = pd.read_csv(PROCESSED_DIR / "analysis_base.csv")
    findings = [q1_year(df), q2_month(df), q3_effort(df), q4_space(df), q5_weather(df), q6_inat(df), q7_labels(df)]
    (REPORTS_DIR / "eda_findings.json").write_text(
        json.dumps(findings, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    LOGGER.info("Saved %d EDA findings to %s", len(findings), REPORTS_DIR / "eda_findings.json")


if __name__ == "__main__":
    main()
