"""Audit, clean and integrate the eBird / iNaturalist / weather data.

Outputs:
- data/processed/analysis_base.csv
- reports/audit_metrics.json
- reports/cleaning_examples.csv
- reports/integration_sample.json
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd

import sys as _sys
from pathlib import Path as _Path

# 采集阶段的公共模块（config.py、http_client.py）放在 01-选题与采集/代码
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2] / "01-选题与采集" / "代码"))

from config import INTERIM_DIR, PROCESSED_DIR, TARGET_SPECIES

LOGGER = logging.getLogger(__name__)

BBOX = {"lat_min": 21.5, "lat_max": 24.5, "lon_min": 107.0, "lon_max": 110.5}
REPORTS_DIR = Path(__file__).resolve().parents[2] / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def _extract_hour(values: pd.Series) -> pd.Series:
    parts = values.astype(str).str.extract(r"(\d{1,2}):(\d{2})")
    return pd.to_numeric(parts[0], errors="coerce")


def _safe_json(value):
    if pd.isna(value):
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def audit_and_clean(occurrences: pd.DataFrame) -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    """Return cleaned occurrence rows, audit metrics and before/after examples."""
    raw_n = len(occurrences)
    df = occurrences.copy()

    key_fields = ["gbif_id", "event_id", "event_date", "lat", "lon", "species", "individual_count"]
    missing = {field: int(df[field].isna().sum()) if field in df else raw_n for field in key_fields}

    duplicate_gbif = int(df.duplicated(subset=["gbif_id"]).sum()) if "gbif_id" in df else 0
    duplicate_event_species = (
        int(df.duplicated(subset=["event_id", "species"]).sum())
        if {"event_id", "species"}.issubset(df.columns)
        else 0
    )

    df["event_date_parsed"] = pd.to_datetime(df["event_date"], errors="coerce")
    df["lat_num"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lon_num"] = pd.to_numeric(df["lon"], errors="coerce")
    df["count_num"] = pd.to_numeric(df["individual_count"], errors="coerce")

    invalid_date = df["event_date_parsed"].isna() | ~df["event_date_parsed"].dt.year.between(2010, 2025)
    invalid_coord = (
        df["lat_num"].isna()
        | df["lon_num"].isna()
        | ~df["lat_num"].between(BBOX["lat_min"], BBOX["lat_max"])
        | ~df["lon_num"].between(BBOX["lon_min"], BBOX["lon_max"])
    )
    invalid_count = df["count_num"].notna() & ((df["count_num"] < 0) | (df["count_num"] > 10000))
    missing_species = df["species"].isna() | (df["species"].astype(str).str.strip() == "")

    examples = []

    def add_example(issue: str, mask: pd.Series, action: str, detail: str) -> None:
        subset = df[mask]
        if subset.empty:
            return
        row = subset.iloc[0]
        examples.append(
            {
                "issue": issue,
                "raw_record": (
                    f"gbif_id={row.get('gbif_id')}; event_id={row.get('event_id')}; "
                    f"date={row.get('event_date')}; lat={row.get('lat')}; lon={row.get('lon')}; "
                    f"species={row.get('species')}; count={row.get('individual_count')}"
                ),
                "action": action,
                "detail": detail,
            }
        )

    add_example(
        "日期缺失或越界",
        invalid_date,
        "删除",
        "eventDate 无法解析或不在 2010–2025 范围内",
    )
    add_example(
        "坐标缺失或越界",
        invalid_coord,
        "删除",
        f"经纬度缺失或不在南宁缓冲区 {BBOX} 内",
    )
    add_example(
        "个体数异常",
        invalid_count,
        "按缺失处理",
        "individualCount < 0 或 > 10000；聚合时按 0 计入个体数",
    )
    add_example(
        "物种名为空",
        missing_species,
        "删除",
        "无法归入物种，不能构造标签",
    )
    if duplicate_gbif > 0:
        add_example(
            "GBIF 记录重复",
            df.duplicated(subset=["gbif_id"], keep=False),
            "去重保留一条",
            "同一 gbifID 出现多次",
        )

    df = df[~invalid_date & ~invalid_coord & ~missing_species].copy()
    df = df.drop_duplicates(subset=["gbif_id"], keep="first")
    df["count_num"] = df["count_num"].where(~invalid_count, 0)
    df["lat"] = df["lat_num"]
    df["lon"] = df["lon_num"]
    df["event_date"] = df["event_date_parsed"]

    metrics = {
        "raw_occurrences": raw_n,
        "cleaned_occurrences": int(len(df)),
        "removed_occurrences": int(raw_n - len(df)),
        "missing_counts": missing,
        "duplicate_gbif_ids": duplicate_gbif,
        "duplicate_event_species": duplicate_event_species,
        "invalid_date": int(invalid_date.sum()),
        "invalid_coordinate": int(invalid_coord.sum()),
        "invalid_individual_count": int(invalid_count.sum()),
        "missing_species": int(missing_species.sum()),
        "cleaned_date_min": _safe_json(df["event_date"].min()),
        "cleaned_date_max": _safe_json(df["event_date"].max()),
        "cleaned_lat_min": float(df["lat"].min()),
        "cleaned_lat_max": float(df["lat"].max()),
        "cleaned_lon_min": float(df["lon"].min()),
        "cleaned_lon_max": float(df["lon"].max()),
        "unique_event_ids_raw": int(occurrences["event_id"].nunique()),
        "unique_event_ids_clean": int(df["event_id"].nunique()),
        "raw_unique_species": int(occurrences["species"].nunique()),
        "clean_unique_species": int(df["species"].nunique()),
    }

    return df, metrics, pd.DataFrame(examples)


def build_checklists(clean: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Aggregate occurrence rows into checklist rows and add labels."""
    clean = clean.copy()
    clean["event_id"] = clean["event_id"].astype(str)
    clean["species"] = clean["species"].astype(str)

    grouped = (
        clean.groupby("event_id", as_index=False)
        .agg(
            date=("event_date", "first"),
            time=("event_time", "first"),
            lat=("lat", "median"),
            lon=("lon", "median"),
            locality=("locality", "first"),
            recorded_by=("recorded_by", "first"),
            n_records=("species", "size"),
            n_species=("species", "nunique"),
            n_individuals=("count_num", lambda s: s.fillna(0).sum()),
            species_list=("species", lambda s: "|".join(sorted(set(s)))),
        )
    )
    grouped["year"] = grouped["date"].dt.year
    grouped["month"] = grouped["date"].dt.month
    grouped["week"] = grouped["date"].dt.isocalendar().week.astype("Int64")
    grouped["weekday"] = grouped["date"].dt.weekday
    grouped["hour"] = _extract_hour(grouped["time"])
    grouped["is_weekend"] = grouped["weekday"].isin([5, 6]).astype(int)
    grouped["grid_id"] = (
        grouped["lat"].round(2).map(lambda x: f"{x:.2f}")
        + ","
        + grouped["lon"].round(2).map(lambda x: f"{x:.2f}")
    )

    species_sets = grouped["species_list"].str.split("|")
    for scientific_name, chinese_name in TARGET_SPECIES.items():
        grouped[f"y_{chinese_name}"] = species_sets.apply(
            lambda items, sp=scientific_name: int(sp in items)
        )

    raw_checklists = len(grouped)
    one_species = int((grouped["n_species"] == 1).sum())
    base = grouped[grouped["n_species"] >= 2].copy()
    metrics = {
        "checklists_all": raw_checklists,
        "checklists_one_species": one_species,
        "checklists_base": int(len(base)),
        "checklists_removed_for_min_species": one_species,
    }
    return base, metrics


def attach_weather(checklists: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    weather_path = INTERIM_DIR / "weather_city_daily.csv"
    if not weather_path.exists():
        raise FileNotFoundError(f"{weather_path} not found. Run src.collect_weather_city first.")

    weather = pd.read_csv(weather_path)
    weather["date"] = pd.to_datetime(weather["date"], errors="coerce")
    weather = weather.dropna(subset=["date"]).drop_duplicates(subset=["date"])
    weather["temp_range"] = weather["temp_max"] - weather["temp_min"]
    weather["is_rainy"] = (weather["precip"] > 0).astype(int)

    merged = checklists.merge(
        weather[
            [
                "date",
                "temp_max",
                "temp_min",
                "temp_range",
                "precip",
                "wind_max",
                "humidity_mean",
                "is_rainy",
            ]
        ],
        on="date",
        how="left",
    )
    matched = int(merged["temp_max"].notna().sum())
    metrics = {
        "weather_days": int(len(weather)),
        "weather_date_min": _safe_json(weather["date"].min()),
        "weather_date_max": _safe_json(weather["date"].max()),
        "weather_matched_checklists": matched,
        "weather_match_rate": matched / len(merged) if len(merged) else 0.0,
    }
    return merged, metrics


def attach_inaturalist(checklists: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    inat_path = INTERIM_DIR / "inaturalist_observations.csv"
    if not inat_path.exists():
        LOGGER.warning("iNaturalist file not found: %s", inat_path)
        checklists = checklists.copy()
        checklists["inat_records_in_grid"] = 0
        checklists["inat_species_in_grid"] = 0
        return checklists, {"inat_rows": 0, "inat_grids": 0, "inat_match_rate": 0.0}

    inat = pd.read_csv(inat_path)
    inat = inat.dropna(subset=["lat", "lon", "scientific_name"])
    inat["grid_id"] = (
        inat["lat"].round(2).map(lambda x: f"{x:.2f}")
        + ","
        + inat["lon"].round(2).map(lambda x: f"{x:.2f}")
    )

    grid = (
        inat.groupby("grid_id")
        .agg(
            inat_records_in_grid=("observation_id", "count"),
            inat_species_in_grid=("scientific_name", "nunique"),
        )
        .reset_index()
    )

    for scientific_name, chinese_name in TARGET_SPECIES.items():
        support = (
            inat[inat["scientific_name"] == scientific_name]
            .groupby("grid_id")
            .size()
            .rename(f"inat_support_{chinese_name}")
            .reset_index()
        )
        grid = grid.merge(support, on="grid_id", how="left")

    merged = checklists.merge(grid, on="grid_id", how="left")
    count_cols = ["inat_records_in_grid", "inat_species_in_grid"] + [
        f"inat_support_{cn}" for cn in TARGET_SPECIES.values()
    ]
    for col in count_cols:
        if col in merged:
            merged[col] = merged[col].fillna(0).astype(int)

    matched = int((merged["inat_records_in_grid"] > 0).sum())
    metrics = {
        "inat_rows": int(len(inat)),
        "inat_grids": int(grid["grid_id"].nunique()),
        "inat_date_min": _safe_json(pd.to_datetime(inat["observed_on"], errors="coerce").min()),
        "inat_date_max": _safe_json(pd.to_datetime(inat["observed_on"], errors="coerce").max()),
        "inat_matched_checklists": matched,
        "inat_match_rate": matched / len(merged) if len(merged) else 0.0,
    }
    return merged, metrics


def make_integration_sample(
    checklists: pd.DataFrame, clean: pd.DataFrame
) -> dict:
    """Pick one checklist and expose its raw occurrence rows + integrated row."""
    candidates = checklists[
        checklists["n_species"].between(3, 8)
        & checklists["temp_max"].notna()
        & (checklists["inat_records_in_grid"] > 0)
    ]
    if candidates.empty:
        candidates = checklists[checklists["temp_max"].notna()]
    row = candidates.sort_values("date").iloc[0]
    event_id = row["event_id"]
    raw = clean[clean["event_id"].astype(str) == str(event_id)]

    return {
        "event_id": event_id,
        "raw_occurrences": raw[
            ["gbif_id", "species", "individual_count", "event_date", "lat", "lon", "locality"]
        ].to_dict(orient="records"),
        "integrated_checklist": {
            key: _safe_json(row[key])
            for key in [
                "event_id",
                "date",
                "year",
                "month",
                "hour",
                "lat",
                "lon",
                "grid_id",
                "n_species",
                "n_individuals",
                "species_list",
                "temp_max",
                "temp_min",
                "precip",
                "humidity_mean",
                "inat_records_in_grid",
                "inat_species_in_grid",
            ]
            if key in row
        },
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    occurrences = pd.read_csv(INTERIM_DIR / "ebird_occurrences.csv")
    clean, audit_metrics, examples = audit_and_clean(occurrences)
    checklists, checklist_metrics = build_checklists(clean)
    checklists, weather_metrics = attach_weather(checklists)
    checklists, inat_metrics = attach_inaturalist(checklists)
    checklists["grid_checklist_count"] = checklists.groupby("grid_id")["event_id"].transform("count")

    audit_metrics.update(checklist_metrics)
    audit_metrics.update(weather_metrics)
    audit_metrics.update(inat_metrics)
    audit_metrics["target_positive_counts"] = {
        cn: int(checklists[f"y_{cn}"].sum()) for cn in TARGET_SPECIES.values()
    }
    audit_metrics["target_positive_rates"] = {
        cn: float(checklists[f"y_{cn}"].mean()) for cn in TARGET_SPECIES.values()
    }

    one_species_events = clean.groupby("event_id")["species"].nunique()
    one_species_events = one_species_events[one_species_events == 1].index
    if len(one_species_events):
        event_id = one_species_events[0]
        row = clean[clean["event_id"].astype(str) == str(event_id)].iloc[0]
        examples = pd.concat(
            [
                examples,
                pd.DataFrame(
                    [
                        {
                            "issue": "单物种清单",
                            "raw_record": (
                                f"event_id={event_id}; date={row['event_date']}; "
                                f"species={row['species']}; n_species=1"
                            ),
                            "action": "从基础数据删除",
                            "detail": "不能把未记录物种当作可靠负样本，保留在原始数据中备查",
                        }
                    ]
                ),
            ],
            ignore_index=True,
        )

    out_path = PROCESSED_DIR / "analysis_base.csv"
    checklists.to_csv(out_path, index=False)
    examples.to_csv(REPORTS_DIR / "cleaning_examples.csv", index=False)
    sample = make_integration_sample(checklists, clean)
    (REPORTS_DIR / "integration_sample.json").write_text(
        json.dumps(sample, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    (REPORTS_DIR / "audit_metrics.json").write_text(
        json.dumps(audit_metrics, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )

    LOGGER.info("Saved %d checklists to %s", len(checklists), out_path)
    LOGGER.info("Audit metrics: %s", json.dumps(audit_metrics, ensure_ascii=False))


if __name__ == "__main__":
    main()
