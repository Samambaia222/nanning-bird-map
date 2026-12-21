"""Core prediction, validation and recommendation logic for the desktop app."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

import joblib
import numpy as np
import pandas as pd

APP_DIR = Path(__file__).resolve().parent
ASSET_DIR = APP_DIR / "assets"
MODEL_DIR = ASSET_DIR / "models"
SAMPLE_PATH = ASSET_DIR / "sample_input.csv"
METADATA_PATH = MODEL_DIR / "model_metadata.json"

SPECIES = ["红耳鹎", "池鹭", "白鹡鸰"]
FEATURES = [
    "month",
    "week",
    "weekday",
    "hour",
    "lat",
    "lon",
    "temp_max",
    "temp_min",
    "temp_range",
    "precip",
    "wind_max",
    "humidity_mean",
    "is_rainy",
]
REQUIRED_COLUMNS = [
    "date",
    "time",
    "lat",
    "lon",
    "temp_max",
    "temp_min",
    "precip",
    "wind_max",
    "humidity_mean",
]
MODEL_FILES = {
    "红耳鹎": "红耳鹎_map.joblib",
    "池鹭": "池鹭_map.joblib",
    "白鹡鸰": "白鹡鸰_map.joblib",
}
DEFAULT_THRESHOLDS = {"红耳鹎": 0.51, "池鹭": 0.38, "白鹡鸰": 0.46}

DEFAULTS = {
    "date": "2025-01-02",
    "time": "09:30",
    "lat": "22.7858",
    "lon": "108.3894",
    "temp_max": "24.9",
    "temp_min": "10.8",
    "precip": "0.0",
    "wind_max": "10.4",
    "humidity_mean": "58.0",
    "is_rainy": "0",
}

SAMPLE_NOTE = "样例输入，可修改日期、位置和天气后重新预测"


class InputError(ValueError):
    """Raised when user input or an imported file cannot be used."""


@dataclass
class PredictionResult:
    probabilities: dict[str, float]
    levels: dict[str, str]
    top_species: str
    top_probability: float
    recommendation: str
    best_month: int
    best_month_probability: float


def _parse_date(value: str) -> datetime:
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d")
    except ValueError as exc:
        raise InputError("日期格式应为 YYYY-MM-DD，例如 2025-04-12。") from exc


def _parse_time(value: str) -> datetime:
    text = str(value).strip()
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise InputError("时间格式应为 HH:MM，例如 07:30。")


def _number(name: str, value, minimum: float | None = None, maximum: float | None = None) -> float:
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise InputError(f"{name} 必须是数字，当前值为“{value}”。") from exc
    if not np.isfinite(number):
        raise InputError(f"{name} 不能为空或无穷大。")
    if minimum is not None and number < minimum:
        raise InputError(f"{name} 不能小于 {minimum}。")
    if maximum is not None and number > maximum:
        raise InputError(f"{name} 不能大于 {maximum}。")
    return number


def build_feature_dict(
    date_value: str,
    time_value: str,
    lat,
    lon,
    temp_max,
    temp_min,
    precip,
    wind_max,
    humidity_mean,
    is_rainy,
) -> dict:
    """Validate one observation and return the 13 model features."""
    date = _parse_date(date_value)
    time = _parse_time(time_value)
    latitude = _number("纬度", lat, 20.0, 25.0)
    longitude = _number("经度", lon, 105.0, 112.0)
    tmax = _number("最高温", temp_max, -10.0, 50.0)
    tmin = _number("最低温", temp_min, -20.0, 45.0)
    rain = _number("降水", precip, 0.0, 500.0)
    wind = _number("最大风速", wind_max, 0.0, 100.0)
    humidity = _number("平均湿度", humidity_mean, 0.0, 100.0)
    rainy = int(_number("是否降雨", is_rainy, 0, 1))
    if tmin > tmax:
        raise InputError("最低温不能高于最高温。")
    if rainy not in (0, 1):
        raise InputError("是否降雨只能填 0 或 1。")
    return {
        "month": date.month,
        "week": int(date.isocalendar().week),
        "weekday": date.weekday(),
        "hour": time.hour + time.minute / 60.0,
        "lat": latitude,
        "lon": longitude,
        "temp_max": tmax,
        "temp_min": tmin,
        "temp_range": tmax - tmin,
        "precip": rain,
        "wind_max": wind,
        "humidity_mean": humidity,
        "is_rainy": rainy,
    }


def risk_level(probability: float, threshold: float) -> str:
    if probability >= threshold + 0.20:
        return "高"
    if probability >= threshold:
        return "中"
    return "低"


def risk_color(level: str) -> tuple[int, int, int]:
    return {
        "高": (196, 70, 55),
        "中": (202, 138, 4),
        "低": (45, 122, 88),
    }.get(level, (90, 90, 90))


class Predictor:
    def __init__(self, model_dir: Path = MODEL_DIR, metadata_path: Path = METADATA_PATH):
        self.model_dir = Path(model_dir)
        self.metadata_path = Path(metadata_path)
        self.models = {}
        self.thresholds = dict(DEFAULT_THRESHOLDS)
        self.metadata = {}
        self._load()

    def _load(self) -> None:
        if self.metadata_path.exists():
            self.metadata = json.loads(self.metadata_path.read_text(encoding="utf-8"))
            for item in self.metadata.get("models", []):
                if item.get("use_case") == "地图模型":
                    self.thresholds[item["species"]] = float(item["threshold"])
        missing = []
        for species, filename in MODEL_FILES.items():
            path = self.model_dir / filename
            if not path.exists():
                missing.append(str(path))
                continue
            self.models[species] = joblib.load(path)
        if missing:
            raise InputError("模型文件缺失：\n" + "\n".join(missing))

    def _matrix(self, rows: Iterable[dict]) -> pd.DataFrame:
        return pd.DataFrame(list(rows), columns=FEATURES)

    def predict_features(self, feature_dict: dict) -> dict[str, float]:
        frame = self._matrix([feature_dict])
        result = {}
        for species in SPECIES:
            result[species] = float(self.models[species].predict_proba(frame)[0, 1])
        return result

    def predict_one(self, values: dict) -> PredictionResult:
        features = build_feature_dict(
            values["date"],
            values["time"],
            values["lat"],
            values["lon"],
            values["temp_max"],
            values["temp_min"],
            values["precip"],
            values["wind_max"],
            values["humidity_mean"],
            values["is_rainy"],
        )
        probabilities = self.predict_features(features)
        levels = {
            species: risk_level(probabilities[species], self.thresholds[species])
            for species in SPECIES
        }
        top_species = max(probabilities, key=probabilities.get)
        top_probability = probabilities[top_species]
        curve = self.monthly_curve(features, top_species)
        best_month = max(curve, key=curve.get)
        best_month_probability = curve[best_month]
        recommendation = self._recommendation(
            top_species, top_probability, best_month, best_month_probability
        )
        return PredictionResult(
            probabilities=probabilities,
            levels=levels,
            top_species=top_species,
            top_probability=top_probability,
            recommendation=recommendation,
            best_month=best_month,
            best_month_probability=best_month_probability,
        )

    def monthly_curve(self, base_features: dict, species: str) -> dict[int, float]:
        rows = []
        for month in range(1, 13):
            row = dict(base_features)
            row["month"] = month
            # Use the 15th so the month change is not confounded with day 31.
            date = datetime(2025, month, 15)
            row["week"] = int(date.isocalendar().week)
            row["weekday"] = date.weekday()
            rows.append(row)
        frame = self._matrix(rows)
        proba = self.models[species].predict_proba(frame)[:, 1]
        return {month: float(value) for month, value in zip(range(1, 13), proba)}

    def _recommendation(
        self,
        top_species: str,
        top_probability: float,
        best_month: int,
        best_month_probability: float,
    ) -> str:
        if top_probability >= 0.75:
            strength = "较高"
        elif top_probability >= 0.55:
            strength = "中等"
        else:
            strength = "偏低"
        return (
            f"本次条件下，{top_species}的预测出现概率最高，为 {top_probability:.1%}，"
            f"属于{strength}水平；在该地点和天气条件下，{best_month} 月的模型概率最高"
            f"（{best_month_probability:.1%}）。建议优先在该月份、天气稳定的清晨观察，"
            "并把结果当作相对风险排序，而不是真实占据概率。"
        )

    def predict_batch(self, frame: pd.DataFrame) -> pd.DataFrame:
        if frame.empty:
            raise InputError("文件中没有数据行。")
        missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
        if missing:
            raise InputError("缺少必要列：" + "、".join(missing))
        if "is_rainy" not in frame.columns:
            frame = frame.copy()
            frame["is_rainy"] = (pd.to_numeric(frame["precip"], errors="coerce") > 0).astype(int)
        rows = []
        errors = []
        for index, row in frame.iterrows():
            try:
                rows.append(
                    build_feature_dict(
                        row["date"],
                        row["time"],
                        row["lat"],
                        row["lon"],
                        row["temp_max"],
                        row["temp_min"],
                        row["precip"],
                        row["wind_max"],
                        row["humidity_mean"],
                        row["is_rainy"],
                    )
                )
            except InputError as exc:
                errors.append(f"第 {index + 2} 行：{exc}")
        if errors:
            preview = "\n".join(errors[:8])
            more = f"\n……另有 {len(errors) - 8} 行错误" if len(errors) > 8 else ""
            raise InputError("导入文件存在格式问题：\n" + preview + more)
        features = self._matrix(rows)
        result = frame.copy()
        for species in SPECIES:
            result[f"{species}_概率"] = self.models[species].predict_proba(features)[:, 1]
            result[f"{species}_等级"] = [
                risk_level(float(value), self.thresholds[species])
                for value in result[f"{species}_概率"]
            ]
        result["首选物种"] = result[[f"{species}_概率" for species in SPECIES]].idxmax(axis=1)
        result["首选物种"] = result["首选物种"].str.replace("_概率", "", regex=False)
        result["最高概率"] = result[[f"{species}_概率" for species in SPECIES]].max(axis=1)
        return result


def read_table(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise InputError(f"文件不存在：{path}")
    if path.suffix.lower() not in {".csv", ".txt"}:
        raise InputError("目前支持 CSV 文件（.csv）。")
    last_error = None
    for encoding in ("utf-8-sig", "utf-8", "gbk"):
        try:
            return pd.read_csv(path, encoding=encoding)
        except UnicodeDecodeError as exc:
            last_error = exc
        except pd.errors.EmptyDataError as exc:
            raise InputError("文件是空的，或者没有表头。") from exc
        except Exception as exc:
            raise InputError(f"读取文件失败：{exc}") from exc
    raise InputError(f"无法识别文件编码：{last_error}")


def write_results(frame: pd.DataFrame, path: str | Path) -> None:
    path = Path(path)
    try:
        frame.to_csv(path, index=False, encoding="utf-8-sig")
    except Exception as exc:
        raise InputError(f"保存结果失败：{exc}") from exc


def model_summary_rows() -> list[list[str]]:
    if not METADATA_PATH.exists():
        return []
    metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    rows = []
    for item in metadata.get("models", []):
        if item.get("use_case") != "地图模型":
            continue
        metrics = item.get("test_metrics", {})
        rows.append(
            [
                item["species"],
                "环境时空随机森林" if item["species"] == "红耳鹎" else (
                    "环境时空软投票" if item["species"] == "池鹭" else "环境时空极端随机树"
                ),
                f"{float(item['threshold']):.2f}",
                f"{float(metrics.get('pr_auc', 0)):.3f}",
                f"{float(metrics.get('roc_auc', 0)):.3f}",
                f"{float(metrics.get('f1', 0)):.3f}",
            ]
        )
    return rows
