"""Build one row per eBird checklist and attach labels + weather features."""

from __future__ import annotations

import argparse
import logging

import pandas as pd

import sys as _sys
from pathlib import Path as _Path

# 采集阶段的公共模块（config.py、http_client.py）放在 01-选题与采集/代码
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2] / "01-选题与采集" / "代码"))

from config import INTERIM_DIR, PROCESSED_DIR, TARGET_SPECIES

LOGGER = logging.getLogger(__name__)


def _extract_hour(values: pd.Series) -> pd.Series:
    parts = values.astype(str).str.extract(r"(\d{1,2}):(\d{2})")
    return pd.to_numeric(parts[0], errors="coerce")


def build_checklist_table(occurrences: pd.DataFrame) -> pd.DataFrame:
    """Aggregate occurrence rows into checklist rows and create 0/1 labels."""
    df = occurrences.copy()
    df["event_date"] = pd.to_datetime(df["event_date"], errors="coerce")
    df = df.dropna(subset=["event_id", "event_date", "lat", "lon", "species"])

    grouped = (
        df.groupby("event_id", as_index=False)
        .agg(
            date=("event_date", "first"),
            time=("event_time", "first"),
            lat=("lat", "first"),
            lon=("lon", "first"),
            locality=("locality", "first"),
            n_species=("species", "nunique"),
            n_individuals=("individual_count", lambda s: s.fillna(0).sum()),
            species_list=("species", lambda s: "|".join(sorted(set(s)))),
        )
    )

    grouped = grouped[grouped["n_species"] >= 2].copy()
    species_sets = grouped["species_list"].str.split("|")
    for scientific_name, chinese_name in TARGET_SPECIES.items():
        grouped[f"y_{chinese_name}"] = species_sets.apply(
            lambda items, sp=scientific_name: int(sp in items)
        )

    grouped["year"] = grouped["date"].dt.year
    grouped["month"] = grouped["date"].dt.month
    grouped["week"] = grouped["date"].dt.isocalendar().week.astype("Int64")
    grouped["weekday"] = grouped["date"].dt.weekday
    grouped["hour"] = _extract_hour(grouped["time"])

    return grouped


def attach_weather(checklists: pd.DataFrame) -> pd.DataFrame:
    weather_path = INTERIM_DIR / "weather_daily.csv"
    if not weather_path.exists():
        LOGGER.warning("Weather file not found: %s", weather_path)
        return checklists

    weather = pd.read_csv(weather_path)
    weather["date"] = pd.to_datetime(weather["date"], errors="coerce")
    weather = weather.dropna(subset=["date", "lat_key", "lon_key"])
    weather = weather.rename(columns={"date": "weather_date"})
    weather["lat_key"] = weather["lat_key"].round(2)
    weather["lon_key"] = weather["lon_key"].round(2)

    checklists = checklists.copy()
    checklists["weather_date"] = pd.to_datetime(checklists["date"]).dt.normalize()
    checklists["lat_key"] = checklists["lat"].round(2)
    checklists["lon_key"] = checklists["lon"].round(2)

    merged = checklists.merge(
        weather[
            [
                "weather_date",
                "lat_key",
                "lon_key",
                "temp_max",
                "temp_min",
                "precip",
                "wind_max",
            ]
        ],
        on=["weather_date", "lat_key", "lon_key"],
        how="left",
    )
    return merged.drop(columns=["weather_date", "lat_key", "lon_key"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        default=str(INTERIM_DIR / "ebird_occurrences.csv"),
        help="Path to the normalized eBird occurrence CSV.",
    )
    parser.add_argument(
        "--output",
        default=str(PROCESSED_DIR / "checklists.csv"),
        help="Path for the checklist-level output CSV.",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    occurrences = pd.read_csv(args.input)
    checklists = build_checklist_table(occurrences)
    checklists = attach_weather(checklists)

    checklists.to_csv(args.output, index=False)
    LOGGER.info("Saved %d checklists to %s", len(checklists), args.output)
    for cn in TARGET_SPECIES.values():
        column = f"y_{cn}"
        if column in checklists:
            LOGGER.info("%s positive rate: %.2f%%", cn, checklists[column].mean() * 100)


if __name__ == "__main__":
    main()
