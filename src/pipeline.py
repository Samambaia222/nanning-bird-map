"""Run a small end-to-end demo pipeline.

Usage:
    python -m src.pipeline --demo
    python -m src.pipeline --ebird-pages 0 --inat-pages 0 --weather-limit 0
"""

from __future__ import annotations

import argparse
import subprocess
import sys


def run(module: str, *args: str) -> None:
    command = [sys.executable, "-m", module, *args]
    print("\n$", " ".join(command))
    subprocess.run(command, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="Use a small sample.")
    parser.add_argument("--ebird-pages", type=int, default=None)
    parser.add_argument("--inat-pages", type=int, default=None)
    parser.add_argument("--weather-limit", type=int, default=None)
    args = parser.parse_args()

    if args.demo:
        ebird_pages = 2
        inat_pages = 1
        weather_limit = 20
    else:
        ebird_pages = 5 if args.ebird_pages is None else args.ebird_pages
        inat_pages = 2 if args.inat_pages is None else args.inat_pages
        weather_limit = 50 if args.weather_limit is None else args.weather_limit

    run("src.collect_ebird_gbif", "--max-pages", str(ebird_pages))
    run("src.collect_inaturalist", "--max-pages", str(inat_pages))
    run("src.collect_weather", "--limit", str(weather_limit))
    run("src.build_dataset")
    run("src.train")


if __name__ == "__main__":
    main()
