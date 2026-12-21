"""Fetch one city-level daily weather series for Nanning.

The checklist-level weather join in ``collect_weather.py`` can require many
requests.  For the dataset report we use one representative point in Nanning
and merge weather by date, which is simpler and reproducible.
"""

from __future__ import annotations

import argparse
import json
import logging

import pandas as pd

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))

from config import INTERIM_DIR, RAW_DIR, WEATHER_URL
from http_client import get_json, make_session

LOGGER = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lat", type=float, default=22.82)
    parser.add_argument("--lon", type=float, default=108.37)
    parser.add_argument("--start", default="2010-01-01")
    parser.add_argument("--end", default="2025-12-31")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    raw_dir = RAW_DIR / "weather_city"
    raw_dir.mkdir(parents=True, exist_ok=True)
    cache_path = raw_dir / f"nanning_{args.start}_{args.end}.json"

    if cache_path.exists() and not args.refresh:
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
        LOGGER.info("Using cached weather response %s", cache_path.name)
    else:
        params = {
            "latitude": args.lat,
            "longitude": args.lon,
            "start_date": args.start,
            "end_date": args.end,
            "daily": (
                "temperature_2m_max,temperature_2m_min,precipitation_sum,"
                "wind_speed_10m_max,relative_humidity_2m_mean"
            ),
            "timezone": "Asia/Shanghai",
        }
        payload = get_json(make_session(), WEATHER_URL, params)
        cache_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        LOGGER.info("Downloaded weather response to %s", cache_path)

    daily = payload.get("daily") or {}
    df = pd.DataFrame(
        {
            "date": daily.get("time", []),
            "temp_max": daily.get("temperature_2m_max", []),
            "temp_min": daily.get("temperature_2m_min", []),
            "precip": daily.get("precipitation_sum", []),
            "wind_max": daily.get("wind_speed_10m_max", []),
            "humidity_mean": daily.get("relative_humidity_2m_mean", []),
        }
    )
    out_path = INTERIM_DIR / "weather_city_daily.csv"
    df.to_csv(out_path, index=False)
    LOGGER.info("Saved %d weather days to %s", len(df), out_path)


if __name__ == "__main__":
    main()
