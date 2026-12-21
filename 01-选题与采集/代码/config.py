"""Project-wide constants and paths."""

from pathlib import Path


def _find_project_root(start: Path) -> Path:
    """定位仓库根目录（含 data/ 与 01-选题与采集/ 的那一层）。"""
    for candidate in (start, *start.parents):
        if (candidate / "data").is_dir() and (candidate / "01-选题与采集").is_dir():
            return candidate
    return start


ROOT = _find_project_root(Path(__file__).resolve().parent)
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"
MODELS_DIR = ROOT / "models"

for _path in (RAW_DIR, INTERIM_DIR, PROCESSED_DIR, MODELS_DIR):
    _path.mkdir(parents=True, exist_ok=True)

# eBird Observation Dataset, published through GBIF.
EBIRD_DATASET_KEY = "4fa7b334-ce0d-4e88-aaae-2e0c138d049e"
NANNING_GADM_GID = "CHN.7.11_1"
NANNING_PLACE_ID = 27917

YEAR_START = 2010
YEAR_END = 2025

# Scientific name -> Chinese display name.
TARGET_SPECIES = {
    "Pycnonotus jocosus": "红耳鹎",
    "Ardeola bacchus": "池鹭",
    "Motacilla alba": "白鹡鸰",
}

TARGET_COLUMNS = {cn: f"y_{cn}" for cn in TARGET_SPECIES.values()}

EBIRD_URL = "https://api.gbif.org/v1/occurrence/search"
INAT_URL = "https://api.inaturalist.org/v1/observations"
INAT_TAXA_URL = "https://api.inaturalist.org/v1/taxa"
WEATHER_URL = "https://archive-api.open-meteo.com/v1/archive"
