"""Download eBird occurrence records for Nanning through the GBIF API.

The eBird Observation Dataset is published on GBIF.  Each row is an
occurrence record; rows sharing an ``eventID`` belong to the same birding
checklist.  We keep the raw JSON pages so that a failed run can resume
without re-downloading everything.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import pandas as pd

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))

from config import (
    EBIRD_DATASET_KEY,
    EBIRD_URL,
    INTERIM_DIR,
    NANNING_GADM_GID,
    RAW_DIR,
    YEAR_END,
    YEAR_START,
)
from http_client import get_json, make_session

LOGGER = logging.getLogger(__name__)
PAGE_SIZE = 300


def fetch_pages(max_pages: int, refresh: bool) -> list[dict]:
    """Fetch raw GBIF pages and return the concatenated occurrence records."""
    raw_dir = RAW_DIR / "ebird_gbif"
    raw_dir.mkdir(parents=True, exist_ok=True)
    session = make_session()

    records: list[dict] = []
    offset = 0
    page_index = 0
    total = None

    while True:
        page_path = raw_dir / f"page_{page_index:04d}.json"
        if page_path.exists() and not refresh:
            page = json.loads(page_path.read_text(encoding="utf-8"))
            LOGGER.info("Using cached page %s", page_path.name)
        else:
            params = {
                "datasetKey": EBIRD_DATASET_KEY,
                "gadmGid": NANNING_GADM_GID,
                "hasCoordinate": "true",
                "year": f"{YEAR_START},{YEAR_END}",
                "limit": PAGE_SIZE,
                "offset": offset,
            }
            LOGGER.info("Downloading page %d (offset=%d)", page_index, offset)
            page = get_json(session, EBIRD_URL, params)
            page_path.write_text(
                json.dumps(page, ensure_ascii=False, indent=2), encoding="utf-8"
            )

        if total is None:
            total = int(page.get("count", 0))
            LOGGER.info("GBIF reports %d occurrence records", total)

        page_records = page.get("results", [])
        records.extend(page_records)

        if not page_records or len(page_records) < PAGE_SIZE:
            break
        if max_pages and page_index + 1 >= max_pages:
            break
        if total is not None and len(records) >= total:
            break

        offset += PAGE_SIZE
        page_index += 1

    return records


def normalize(records: list[dict]) -> pd.DataFrame:
    """Convert raw GBIF records into a small, stable occurrence table."""
    rows = []
    for rec in records:
        rows.append(
            {
                "gbif_id": rec.get("gbifID"),
                "event_id": rec.get("eventID"),
                "event_date": rec.get("eventDate"),
                "event_time": rec.get("eventTime"),
                "locality": rec.get("locality"),
                "lat": rec.get("decimalLatitude"),
                "lon": rec.get("decimalLongitude"),
                "species": rec.get("species"),
                "scientific_name": rec.get("scientificName"),
                "common_name": rec.get("vernacularName"),
                "individual_count": rec.get("individualCount"),
                "recorded_by": rec.get("recordedBy"),
                "dataset_name": rec.get("datasetName"),
            }
        )

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.drop_duplicates(subset=["gbif_id", "event_id", "species"])
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--max-pages",
        type=int,
        default=5,
        help="Maximum number of GBIF pages to download. Use 0 for all pages.",
    )
    parser.add_argument("--refresh", action="store_true", help="Ignore cached pages.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    records = fetch_pages(args.max_pages, args.refresh)
    df = normalize(records)

    out_path = INTERIM_DIR / "ebird_occurrences.csv"
    df.to_csv(out_path, index=False)
    LOGGER.info("Saved %d occurrence rows to %s", len(df), out_path)


if __name__ == "__main__":
    main()
