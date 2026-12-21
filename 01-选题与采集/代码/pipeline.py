"""Run a small end-to-end demo pipeline from data collection to baseline models.

Usage:
    python "01-选题与采集/代码/pipeline.py" --demo
    python "01-选题与采集/代码/pipeline.py" --ebird-pages 0 --inat-pages 0 --weather-limit 0
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

CODE_01 = Path(__file__).resolve().parent
ROOT = CODE_01.parents[1]
CODE_02 = ROOT / "02-数据集构建" / "代码"
CODE_03 = ROOT / "03-建模实验" / "代码"


def run(script: Path, *args: str) -> None:
    command = [sys.executable, str(script), *args]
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

    run(CODE_01 / "collect_ebird_gbif.py", "--max-pages", str(ebird_pages))
    run(CODE_01 / "collect_inaturalist.py", "--max-pages", str(inat_pages))
    run(CODE_01 / "collect_weather.py", "--limit", str(weather_limit))
    run(CODE_02 / "build_dataset.py")
    run(CODE_03 / "train.py")


if __name__ == "__main__":
    main()
