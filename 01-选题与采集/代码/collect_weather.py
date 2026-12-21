"""Fetch daily historical weather for unique checklist date/location pairs.

The Open-Meteo Archive API is free and does not require an API key.  We
round coordinates to two decimals to keep the number of requests small.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging

import pandas as pd

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))

from config import INTERIM_DIR, RAW_DIR, WEATHER_URL
from http_client import get_json, make_session

LOGGER = logging.getLogger(__name__)


def _cache_path(date: str, lat: float, lon: float):
    cache_dir = RAW_DIR / "weather"
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = f"{date}_{lat:.2f}_{lon:.2f}".replace("-", "")
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]
    return cache_dir / f"{date}_{lat:.2f}_{lon:.2f}_{digest}.json"


def fetch_weather(max_pairs: int, refresh: bool) -> pd.DataFrame:
    occurrences_path = INTERIM_DIR / "ebird_occurrences.csv"
    if not occurrences_path.exists():
        raise FileNotFoundError(
            f"{occurrences_path} not found. Run src.collect_ebird_gbif first."
        )

    occurrences = pd.read_csv(occurrences_path)
    occurrences = occurrences.dropna(subset=["event_date", "lat", "lon"])
    occurrences["date"] = pd.to_datetime(occurrences["event_date"], errors="coerce").dt.date
    occurrences = occurrences.dropna(subset=["date"])
    occurrences["lat_key"] = occurrences["lat"].round(2)
    occurrences["lon_key"] = occurrences["lon"].round(2)

    pairs = (
        occurrences[["date", "lat_key", "lon_key"]]
        .drop_duplicates()
        .sort_values(["date", "lat_key", "lon_key"])
    )
    if max_pairs:
        pairs = pairs.head(max_pairs)
    LOGGER.info("Fetching weather for %d unique date/location pairs", len(pairs))

    session = make_session()
    rows = []
    for _, pair in pairs.iterrows():
        date = pair["date"].isoformat()
        lat = float(pair["lat_key"])
        lon = float(pair["lon_key"])
        cache_path = _cache_path(date, lat, lon)

        if cache_path.exists() and not refresh:
            payload = json.loads(cache_path.read_text(encoding="utf-8"))
        else:
            params = {
                "latitude": lat,
                "longitude": lon,
                "start_date": date,
                "end_date": date,
                "daily": (
                    "temperature_2m_max,temperature_2m_min,"
                    "precipitation_sum,wind_speed_10m_max"
                ),
                "timezone": "Asia/Shanghai",
            }
            payload = get_json(session, WEATHER_URL, params)
            cache_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )

        daily = payload.get("daily") or {}

        def first(key: str):
            values = daily.get(key) or []
            return values[0] if values else None

        rows.append(
            {
                "date": date,
                "lat_key": lat,
                "lon_key": lon,
                "temp_max": first("temperature_2m_max"),
                "temp_min": first("temperature_2m_min"),
                "precip": first("precipitation_sum"),
                "wind_max": first("wind_speed_10m_max"),
            }
        )

    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--limit",
        type=int,
        default=50,
        help="Number of unique date/location pairs to fetch. Use 0 for all.",
    )
    parser.add_argument("--refresh", action="store_true", help="Ignore cached responses.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    df = fetch_weather(args.limit, args.refresh)
    out_path = INTERIM_DIR / "weather_daily.csv"
    df.to_csv(out_path, index=False)
    LOGGER.info("Saved %d weather rows to %s", len(df), out_path)


if __name__ == "__main__":
    main()
