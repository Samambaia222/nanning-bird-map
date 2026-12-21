"""Train baseline models for the three target bird species.

This is deliberately a tabular baseline, not a deep-learning pipeline:
Logistic regression, random forest, and (optionally) LightGBM.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

import sys as _sys
from pathlib import Path as _Path

# 采集阶段的公共模块（config.py、http_client.py）放在 01-选题与采集/代码
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2] / "01-选题与采集" / "代码"))

from config import MODELS_DIR, PROCESSED_DIR, TARGET_COLUMNS

LOGGER = logging.getLogger(__name__)

BASE_FEATURES = ["month", "week", "weekday", "hour", "lat", "lon"]
EFFORT_FEATURES = ["n_species", "n_individuals"]
WEATHER_FEATURES = ["temp_max", "temp_min", "precip", "wind_max"]


def available_features(df: pd.DataFrame, include_effort: bool) -> list[str]:
    columns = BASE_FEATURES + WEATHER_FEATURES
    if include_effort:
        columns += EFFORT_FEATURES
    return [column for column in columns if column in df.columns]


def make_models() -> dict:
    models = {
        "logistic": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                (
                    "model",
                    LogisticRegression(
                        max_iter=2000, class_weight="balanced", random_state=42
                    ),
                ),
            ]
        ),
        "random_forest": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "model",
                    RandomForestClassifier(
                        n_estimators=300,
                        min_samples_leaf=2,
                        class_weight="balanced_subsample",
                        n_jobs=-1,
                        random_state=42,
                    ),
                ),
            ]
        ),
    }

    try:
        from lightgbm import LGBMClassifier

        models["lightgbm"] = Pipeline(
            [
                (
                    "model",
                    LGBMClassifier(
                        n_estimators=300,
                        learning_rate=0.05,
                        num_leaves=31,
                        class_weight="balanced",
                        random_state=42,
                        verbose=-1,
                    ),
                ),
            ]
        )
    except ImportError:
        LOGGER.warning("LightGBM is not installed; skipping the LightGBM model.")

    return models


def split_data(df: pd.DataFrame, target: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Prefer a time-based split; fall back to a stratified random split."""
    years = pd.to_numeric(df["year"], errors="coerce")
    max_year = int(years.max())
    train = df[years < max_year].copy()
    test = df[years == max_year].copy()

    if (
        len(test) >= 20
        and train[target].nunique() == 2
        and test[target].nunique() == 2
    ):
        LOGGER.info("Using time split: train < %d, test == %d", max_year, max_year)
        return train, test

    stratify = df[target] if df[target].value_counts().min() >= 2 else None
    train, test = train_test_split(
        df,
        test_size=0.25,
        random_state=42,
        stratify=stratify,
    )
    LOGGER.info("Using random split (time split was not usable).")
    return train, test


def evaluate(model, X_test: pd.DataFrame, y_test: pd.Series) -> dict:
    proba = model.predict_proba(X_test)[:, 1]
    metrics = {
        "roc_auc": float(roc_auc_score(y_test, proba)),
        "pr_auc": float(average_precision_score(y_test, proba)),
        "brier": float(brier_score_loss(y_test, proba)),
    }
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        default=str(PROCESSED_DIR / "checklists.csv"),
        help="Path to the checklist-level CSV.",
    )
    parser.add_argument(
        "--target",
        default="all",
        help="Chinese target name (e.g. 红耳鹎) or 'all'.",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    df = pd.read_csv(args.input)
    if df.empty:
        raise SystemExit(
            f"{args.input} is empty. Run the collectors and src.build_dataset first."
        )

    if args.target == "all":
        targets = [(cn, col) for cn, col in TARGET_COLUMNS.items() if col in df.columns]
    else:
        if args.target not in TARGET_COLUMNS:
            raise SystemExit(f"Unknown target: {args.target}")
        targets = [(args.target, TARGET_COLUMNS[args.target])]

    feature_sets = {
        "env": available_features(df, include_effort=False),
        "env_effort": available_features(df, include_effort=True),
    }
    models = make_models()
    results = []

    for cn, target in targets:
        subset = df.dropna(subset=[target]).copy()
        if subset[target].nunique() < 2 or subset[target].sum() < 5:
            LOGGER.warning("Skipping %s: not enough positive/negative examples.", cn)
            continue

        train, test = split_data(subset, target)
        if train.empty or test.empty:
            LOGGER.warning("Skipping %s: empty train/test split.", cn)
            continue

        for feature_set_name, features in feature_sets.items():
            if not features:
                continue
            X_train = train[features]
            y_train = train[target].astype(int)
            X_test = test[features]
            y_test = test[target].astype(int)

            for model_name, model in models.items():
                try:
                    model.fit(X_train, y_train)
                    metrics = evaluate(model, X_test, y_test)
                except Exception as exc:  # noqa: BLE001 - keep the experiment running
                    LOGGER.warning("%s / %s / %s failed: %s", cn, feature_set_name, model_name, exc)
                    continue

                slug = target.replace("y_", "")
                model_path = MODELS_DIR / f"{slug}_{feature_set_name}_{model_name}.joblib"
                joblib.dump(model, model_path)

                result = {
                    "species": target,
                    "species_cn": cn,
                    "feature_set": feature_set_name,
                    "model": model_name,
                    "n_train": int(len(train)),
                    "n_test": int(len(test)),
                    "positive_rate_train": float(y_train.mean()),
                    "positive_rate_test": float(y_test.mean()),
                    "features": features,
                    **metrics,
                }
                results.append(result)
                LOGGER.info(
                    "%s / %s / %s: AUC=%.3f  PR-AUC=%.3f  Brier=%.3f",
                    cn,
                    feature_set_name,
                    model_name,
                    metrics["roc_auc"],
                    metrics["pr_auc"],
                    metrics["brier"],
                )

    METRICS_PATH = MODELS_DIR / "metrics.json"
    METRICS_PATH.write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    LOGGER.info("Saved %d experiment rows to %s", len(results), METRICS_PATH)

    if results:
        table = pd.DataFrame(results)[
            ["species_cn", "feature_set", "model", "roc_auc", "pr_auc", "brier"]
        ].sort_values(["species_cn", "feature_set", "roc_auc"], ascending=[True, True, False])
        print(table.to_string(index=False))


if __name__ == "__main__":
    main()
