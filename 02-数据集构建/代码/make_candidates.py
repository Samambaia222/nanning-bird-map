"""Build and compare candidate datasets for the bird-occurrence task."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import pandas as pd

import sys as _sys
from pathlib import Path as _Path

# 采集阶段的公共模块（config.py、http_client.py）放在 01-选题与采集/代码
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2] / "01-选题与采集" / "代码"))

from config import PROCESSED_DIR, ROOT, TARGET_SPECIES

LOGGER = logging.getLogger(__name__)
REPORTS_DIR = Path(__file__).resolve().parents[2] / "reports"
DOCS_DIR = ROOT / "docs"
DATASET_DIR = PROCESSED_DIR / "datasets"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
DATASET_DIR.mkdir(parents=True, exist_ok=True)


def dataset_summary(name: str, df: pd.DataFrame, note: str, design_basis: str) -> dict:
    targets = [f"y_{cn}" for cn in TARGET_SPECIES.values() if f"y_{cn}" in df.columns]
    grid_share = (
        float(df["grid_id"].value_counts(normalize=True).iloc[0])
        if "grid_id" in df.columns and len(df)
        else None
    )
    return {
        "dataset": name,
        "note": note,
        "design_basis": design_basis,
        "n_rows": int(len(df)),
        "n_columns": int(df.shape[1]),
        "year_min": int(df["year"].min()),
        "year_max": int(df["year"].max()),
        "n_grid_cells": int(df["grid_id"].nunique()),
        "top_grid_share": grid_share,
        "has_effort_features": int(
            all(c in df.columns for c in ["n_species", "n_individuals", "n_records"])
        ),
        **{
            f"positive_{cn}": int(df[col].sum())
            for cn, col in zip(TARGET_SPECIES.values(), targets)
        },
        **{
            f"positive_rate_{cn}": float(df[col].mean())
            for cn, col in zip(TARGET_SPECIES.values(), targets)
        },
    }


def split_final(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    df = df.copy()
    df["split"] = "train"
    df.loc[df["year"] == 2024, "split"] = "valid"
    df.loc[df["year"] >= 2025, "split"] = "test"

    split_df = df[["event_id", "year", "split"]].copy()
    counts = split_df.groupby("split").size().to_dict()
    target_rates = {
        split: {
            cn: float(group[f"y_{cn}"].mean())
            for cn in TARGET_SPECIES.values()
            if f"y_{cn}" in group
        }
        for split, group in df.groupby("split")
    }
    return df, split_df, {"split_counts": counts, "split_positive_rates": target_rates}


def field_dictionary() -> pd.DataFrame:
    rows = [
        ("event_id", "string", "eBird 清单 ID（GBIF eventID）", "eBird/GBIF"),
        ("date", "date", "观鸟日期", "eBird/GBIF"),
        ("time", "string", "观察开始时间", "eBird/GBIF"),
        ("recorded_by", "string", "记录者标识", "eBird/GBIF"),
        ("year", "int", "年份", "派生"),
        ("month", "int", "月份", "派生"),
        ("week", "int", "ISO 周次", "派生"),
        ("weekday", "int", "星期（0=周一）", "派生"),
        ("hour", "int", "开始观察小时", "eBird/GBIF + 派生"),
        ("is_weekend", "int", "是否周末", "派生"),
        ("lat", "float", "清单纬度（WGS84）", "eBird/GBIF"),
        ("lon", "float", "清单经度（WGS84）", "eBird/GBIF"),
        ("grid_id", "string", "0.01° 网格标识", "派生"),
        ("locality", "string", "eBird 地点代码", "eBird/GBIF"),
        ("n_records", "int", "清单内 occurrence 记录数", "派生"),
        ("n_species", "int", "清单内物种数", "派生"),
        ("n_individuals", "int", "清单内个体数合计", "派生"),
        ("species_list", "string", "清单物种列表，以竖线分隔", "派生"),
        ("y_红耳鹎", "0/1", "清单是否记录到红耳鹎", "派生标签"),
        ("y_池鹭", "0/1", "清单是否记录到池鹭", "派生标签"),
        ("y_白鹡鸰", "0/1", "清单是否记录到白鹡鸰", "派生标签"),
        ("temp_max", "float", "日最高气温（°C）", "Open-Meteo"),
        ("temp_min", "float", "日最低气温（°C）", "Open-Meteo"),
        ("temp_range", "float", "日温差（°C）", "派生"),
        ("precip", "float", "日降水量（mm）", "Open-Meteo"),
        ("wind_max", "float", "日最大风速（km/h）", "Open-Meteo"),
        ("humidity_mean", "float", "日平均相对湿度（%）", "Open-Meteo"),
        ("is_rainy", "0/1", "是否降水", "派生"),
        ("inat_records_in_grid", "int", "同网格 iNaturalist 记录数", "iNaturalist"),
        ("inat_species_in_grid", "int", "同网格 iNaturalist 物种数", "iNaturalist"),
        ("inat_support_红耳鹎", "int", "同网格是否有红耳鹎记录", "iNaturalist"),
        ("inat_support_池鹭", "int", "同网格是否有池鹭记录", "iNaturalist"),
        ("inat_support_白鹡鸰", "int", "同网格是否有白鹡鸰记录", "iNaturalist"),
        ("grid_checklist_count", "int", "同网格 eBird 清单数", "派生"),
        ("split", "string", "train / valid / test", "派生"),
    ]
    return pd.DataFrame(rows, columns=["field", "type", "description", "source"])


def write_dataset_doc(selection: dict, fields: pd.DataFrame) -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    split_counts = selection.get("split_counts", {})
    split_rates = selection.get("split_positive_rates", {})
    lines = [
        "# 数据集说明",
        "",
        "本文件由 `src/make_candidates.py` 自动生成，用于说明指南二最终数据集的生成、字段和读取方式。",
        "",
        "## 最终数据集",
        "",
        f"- 数据集：`{selection.get('final_dataset')}`",
        f"- 文件：`data/processed/datasets/final_dataset.csv`",
        f"- 样本数：{selection.get('n_rows', 0):,}",
        f"- 字段数：{selection.get('n_columns', 0)}",
        f"- 选择理由：{selection.get('reason', '')}",
        "",
        "## 数据划分",
        "",
        "| 划分 | 清单数 | 说明 |",
        "|---|---:|---|",
        f"| train | {split_counts.get('train', 0)} | 2023 及以前 |",
        f"| valid | {split_counts.get('valid', 0)} | 2024 |",
        f"| test | {split_counts.get('test', 0)} | 2025 |",
        "",
        "各划分的目标物种正例率如下：",
        "",
        "| 划分 | " + " | ".join(TARGET_SPECIES.values()) + " |",
        "|---|" + "---|" * len(TARGET_SPECIES),
    ]
    for split in ["train", "valid", "test"]:
        rates = split_rates.get(split, {})
        lines.append(
            f"| {split} | "
            + " | ".join(f"{rates.get(cn, 0):.1%}" for cn in TARGET_SPECIES.values())
            + " |"
        )

    lines += [
        "",
        "## 字段说明",
        "",
        "| 字段 | 类型 | 含义 | 来源 |",
        "|---|---|---|---|",
    ]
    for _, row in fields.iterrows():
        lines.append(f"| `{row['field']}` | {row['type']} | {row['description']} | {row['source']} |")

    lines += [
        "",
        "## 生成方式",
        "",
        "在仓库根目录执行：",
        "",
        "```bash",
        "python -m src.collect_ebird_gbif --max-pages 0",
        "python -m src.collect_inaturalist --max-pages 0",
        "python -m src.collect_weather_city",
        "python -m src.build_analysis_dataset",
        "python -m src.make_candidates --final A_all",
        "python -m src.eda",
        "python -m src.make_dataset_report",
        "```",
        "",
        "## 读取方式",
        "",
        "```python",
        "import pandas as pd",
        'df = pd.read_csv("data/processed/datasets/final_dataset.csv")',
        'split = pd.read_csv("data/processed/datasets/split_assignments.csv")',
        'print(df.shape, split["split"].value_counts())',
        "```",
        "",
    ]
    (DOCS_DIR / "数据集说明.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", default=str(PROCESSED_DIR / "analysis_base.csv"), help="Base checklist CSV."
    )
    parser.add_argument(
        "--final",
        default="A_all",
        help="Candidate name to use as the final dataset.",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    base = pd.read_csv(args.input)
    base["date"] = pd.to_datetime(base["date"], errors="coerce")

    candidates: dict[str, pd.DataFrame] = {}
    summaries: list[dict] = []

    candidates["A_all"] = base.copy()
    summaries.append(
        dataset_summary(
            "A_all",
            candidates["A_all"],
            "全量清单，保留观测努力字段",
            "作为参照：包含全部年份和全部网格",
        )
    )

    candidates["B_recent"] = base[base["year"] >= 2023].copy()
    summaries.append(
        dataset_summary(
            "B_recent",
            candidates["B_recent"],
            "仅保留 2023 年及以后",
            "EDA 显示 2023 年后记录占绝大多数，减少早期采样制度变化",
        )
    )

    candidates["C_recent_core"] = candidates["B_recent"][
        (candidates["B_recent"]["n_species"] >= 5)
        & (candidates["B_recent"]["n_individuals"] >= 5)
    ].copy()
    summaries.append(
        dataset_summary(
            "C_recent_core",
            candidates["C_recent_core"],
            "近年 + 核心观测努力（物种数≥5、个体数≥5）",
            "EDA 显示低努力清单的目标出现率明显偏低，属于观测偏差",
        )
    )

    candidates["D_inat_supported"] = candidates["C_recent_core"][
        candidates["C_recent_core"]["inat_records_in_grid"] > 0
    ].copy()
    summaries.append(
        dataset_summary(
            "D_inat_supported",
            candidates["D_inat_supported"],
            "核心数据集 ∩ iNaturalist 有记录的网格",
            "用第二数据源筛出被独立观测覆盖的网格，检验覆盖偏差",
        )
    )

    drop_cols = [c for c in ["n_records", "n_species", "n_individuals"] if c in base.columns]
    candidates["E_deploy"] = base.drop(columns=drop_cols).copy()
    summaries.append(
        dataset_summary(
            "E_deploy",
            candidates["E_deploy"],
            "全量清单，但移除观测努力字段",
            "模拟真实部署：预测时拿不到清单物种数和个体数",
        )
    )

    candidates["F_spatial_core"] = candidates["C_recent_core"][
        candidates["C_recent_core"]["grid_checklist_count"] >= 3
    ].copy()
    summaries.append(
        dataset_summary(
            "F_spatial_core",
            candidates["F_spatial_core"],
            "核心数据集 ∩ 同网格至少 3 次清单",
            "EDA 显示样本集中在少数网格，限制稀疏网格可降低空间不均衡",
        )
    )

    for name, df in candidates.items():
        df.to_csv(DATASET_DIR / f"candidate_{name}.csv", index=False)
        LOGGER.info("Saved %s: %d rows", name, len(df))

    summary = pd.DataFrame(summaries)
    summary.to_csv(REPORTS_DIR / "candidate_summary.csv", index=False)
    print(summary.to_string(index=False))

    if args.final not in candidates:
        raise SystemExit(f"Unknown final candidate: {args.final}")
    final = candidates[args.final].copy()
    if final.empty:
        raise SystemExit(f"Final candidate {args.final} is empty.")

    final, split_df, split_info = split_final(final)
    final.to_csv(DATASET_DIR / "final_dataset.csv", index=False)
    split_df.to_csv(DATASET_DIR / "split_assignments.csv", index=False)
    fields = field_dictionary()
    fields.to_csv(REPORTS_DIR / "field_dictionary.csv", index=False)

    selection = {
        "final_dataset": args.final,
        "n_rows": int(len(final)),
        "n_columns": int(final.shape[1]),
        "reason": (
            f"A_all 保留全部 {len(final)} 条清单和 {int(final['year'].min())}–{int(final['year'].max())} 年的完整时间覆盖，训练样本最多；"
            "C_recent_core 保留为低观测努力偏差的敏感性数据集，E_deploy 保留为移除努力字段的部署版本。"
        ),
        **split_info,
    }
    (REPORTS_DIR / "final_dataset_selection.json").write_text(
        json.dumps(selection, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_dataset_doc(selection, fields)
    LOGGER.info("Final dataset: %s (%d rows)", args.final, len(final))
    LOGGER.info("Split counts: %s", split_info["split_counts"])


if __name__ == "__main__":
    main()
