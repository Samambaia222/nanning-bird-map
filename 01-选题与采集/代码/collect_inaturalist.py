"""Download research-grade bird observations from iNaturalist for Nanning."""

from __future__ import annotations

import argparse
import json
import logging

import pandas as pd

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))

from config import (
    INAT_TAXA_URL,
    INAT_URL,
    INTERIM_DIR,
    NANNING_PLACE_ID,
    RAW_DIR,
    YEAR_END,
    YEAR_START,
)
from http_client import get_json, make_session

LOGGER = logging.getLogger(__name__)
PAGE_SIZE = 200


def resolve_aves_taxon(session) -> int:
    """Resolve the iNaturalist taxon id for Aves (birds)."""
    data = get_json(session, INAT_TAXA_URL, {"q": "Aves", "per_page": 1})
    results = data.get("results", [])
    if not results:
        raise RuntimeError("Could not resolve the iNaturalist taxon for Aves.")
    return int(results[0]["id"])


def fetch_observations(max_pages: int, refresh: bool) -> list[dict]:
    session = make_session()
    taxon_id = resolve_aves_taxon(session)
    LOGGER.info("Resolved Aves taxon id: %s", taxon_id)

    raw_dir = RAW_DIR / "inaturalist"
    raw_dir.mkdir(parents=True, exist_ok=True)
    observations: list[dict] = []
    page = 1
    total = None

    while True:
        page_path = raw_dir / f"page_{page:04d}.json"
        if page_path.exists() and not refresh:
            payload = json.loads(page_path.read_text(encoding="utf-8"))
            LOGGER.info("Using cached page %s", page_path.name)
        else:
            params = {
                "taxon_id": taxon_id,
                "place_id": NANNING_PLACE_ID,
                "quality_grade": "research",
                "d1": f"{YEAR_START}-01-01",
                "d2": f"{YEAR_END}-12-31",
                "per_page": PAGE_SIZE,
                "page": page,
            }
            LOGGER.info("Downloading iNaturalist page %d", page)
            payload = get_json(session, INAT_URL, params)
            page_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )

        if total is None:
            total = int(payload.get("total_results", 0))
            LOGGER.info("iNaturalist reports %d research-grade observations", total)

        results = payload.get("results", [])
        observations.extend(results)

        if not results or len(results) < PAGE_SIZE:
            break
        if max_pages and page >= max_pages:
            break
        if total is not None and len(observations) >= total:
            break
        page += 1

    return observations


def _point_from_observation(rec: dict) -> tuple[float | None, float | None]:
    geojson = rec.get("geojson") or {}
    coords = geojson.get("coordinates") or []
    if len(coords) >= 2:
        return float(coords[1]), float(coords[0])
    location = rec.get("location")
    if location and "," in location:
        lat, lon = location.split(",", 1)
        return float(lat), float(lon)
    return None, None


def normalize(observations: list[dict]) -> pd.DataFrame:
    rows = []
    for rec in observations:
        taxon = rec.get("taxon") or {}
        lat, lon = _point_from_observation(rec)
        rows.append(
            {
                "observation_id": rec.get("id"),
                "observed_on": rec.get("observed_on"),
                "time_observed_at": rec.get("time_observed_at"),
                "lat": lat,
                "lon": lon,
                "species_guess": rec.get("species_guess"),
                "scientific_name": taxon.get("name"),
                "common_name": taxon.get("preferred_common_name"),
                "quality_grade": rec.get("quality_grade"),
                "license_code": rec.get("license_code"),
                "user_login": (rec.get("user") or {}).get("login"),
            }
        )

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.drop_duplicates(subset=["observation_id"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--max-pages",
        type=int,
        default=2,
        help="Maximum number of iNaturalist pages. Use 0 for all pages.",
    )
    parser.add_argument("--refresh", action="store_true", help="Ignore cached pages.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    observations = fetch_observations(args.max_pages, args.refresh)
    df = normalize(observations)

    out_path = INTERIM_DIR / "inaturalist_observations.csv"
    df.to_csv(out_path, index=False)
    LOGGER.info("Saved %d observation rows to %s", len(df), out_path)


if __name__ == "__main__":
    main()
