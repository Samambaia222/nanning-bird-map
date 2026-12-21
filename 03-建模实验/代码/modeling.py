"""Guide 3 modelling experiments for the Nanning bird checklist project.

The script deliberately keeps the 2025 test set untouched until the final step.
All model comparison, tuning, feature-set comparison, case analysis and
stability checks use the 2021-2023 training set and the 2024 validation set.

Run:
    python -m src.modeling
"""

from __future__ import annotations

import argparse
import itertools
import json
import warnings
from datetime import date
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from sklearn.base import clone
from sklearn.ensemble import (
    ExtraTreesClassifier,
    HistGradientBoostingClassifier,
    RandomForestClassifier,
    VotingClassifier,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

import sys as _sys
from pathlib import Path as _Path

# 采集阶段的公共模块（config.py、http_client.py）放在 01-选题与采集/代码
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2] / "01-选题与采集" / "代码"))

from config import MODELS_DIR, PROCESSED_DIR, ROOT, TARGET_COLUMNS

warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

OUT_DIR = ROOT / "reports" / "modeling"
FIG_DIR = OUT_DIR / "figures"
MODEL_DIR = MODELS_DIR / "guide3"
DATA_PATH = PROCESSED_DIR / "datasets" / "final_dataset.csv"

SEED = 42
SEEDS = [42, 7, 13, 21, 99, 123, 555, 888, 1024, 2024]

SPECIES = [
    ("红耳鹎", "y_红耳鹎"),
    ("池鹭", "y_池鹭"),
    ("白鹡鸰", "y_白鹡鸰"),
]

ENV_FEATURES = [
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
EFFORT_FEATURES = ["n_records", "n_individuals", "grid_checklist_count"]
INAT_FEATURES = ["inat_records_in_grid", "inat_species_in_grid"]

FEATURE_SETS = {
    "env": ENV_FEATURES,
    "env_effort": ENV_FEATURES + EFFORT_FEATURES,
    "env_effort_inat": ENV_FEATURES + EFFORT_FEATURES + INAT_FEATURES,
}

FEATURE_SET_LABELS = {
    "env": "环境时空",
    "env_effort": "环境时空+观测努力",
    "env_effort_inat": "环境时空+观测努力+iNat",
}

METHOD_LABELS = {
    "prevalence_baseline": "训练集阳性率参照",
    "season_rule_baseline": "月份规则参照",
    "logistic": "逻辑回归",
    "random_forest": "随机森林",
    "extra_trees": "极端随机树",
    "hist_gb": "直方图梯度提升",
    "knn": "K 近邻",
}

INITIAL_PARAMS = {
    "logistic": {"C": 1.0, "class_weight": "balanced"},
    "random_forest": {
        "n_estimators": 300,
        "min_samples_leaf": 2,
        "max_features": "sqrt",
    },
    "extra_trees": {
        "n_estimators": 300,
        "min_samples_leaf": 2,
        "max_features": "sqrt",
    },
    "hist_gb": {
        "max_iter": 200,
        "learning_rate": 0.08,
        "max_leaf_nodes": 31,
    },
    "knn": {"n_neighbors": 15, "weights": "distance"},
}

TUNING_SPECS = {
    "红耳鹎": {
        "method": "random_forest",
        "grid": {
            "n_estimators": [200, 400],
            "max_depth": [None, 6],
            "min_samples_leaf": [1, 2, 4],
            "max_features": ["sqrt", 0.7],
        },
    },
    "池鹭": {
        "method": "logistic",
        "grid": {
            "C": [0.05, 0.2, 1.0, 5.0],
            "class_weight": ["balanced", {0: 1, 1: 2}, {0: 1, 1: 3}],
        },
    },
    "白鹡鸰": {
        "method": "extra_trees",
        "grid": {
            "n_estimators": [200, 400],
            "max_depth": [None, 5, 8],
            "min_samples_leaf": [1, 2, 4],
            "max_features": ["sqrt", 0.7],
        },
    },
}

# Parameters retained after tuning for the ensemble used by 池鹭.
RF_TUNED = {
    "n_estimators": 200,
    "max_depth": None,
    "min_samples_leaf": 1,
    "max_features": "sqrt",
}
ET_TUNED = {
    "n_estimators": 200,
    "max_depth": 5,
    "min_samples_leaf": 4,
    "max_features": "sqrt",
}


def ensure_dirs() -> None:
    for path in (OUT_DIR, FIG_DIR, MODEL_DIR):
        path.mkdir(parents=True, exist_ok=True)


def setup_plot_style() -> None:
    font_path = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-DemiLight.ttc")
    if font_path.exists():
        font_manager.fontManager.addfont(str(font_path))
        family = font_manager.FontProperties(fname=str(font_path)).get_name()
        plt.rcParams["font.family"] = family
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 120
    plt.rcParams["savefig.dpi"] = 220
    plt.rcParams["axes.grid"] = True
    plt.rcParams["grid.alpha"] = 0.25


def load_data() -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH)
    required = {"split", "event_id", "date", "grid_id", *TARGET_COLUMNS.values()}
    missing = required - set(df.columns)
    if missing:
        raise SystemExit(f"final_dataset.csv 缺少字段: {sorted(missing)}")
    df["split"] = df["split"].astype(str)
    for column in TARGET_COLUMNS.values():
        df[column] = pd.to_numeric(df[column], errors="raise").astype(int)
    return df


def build_model(method: str, params: dict | None = None, seed: int = SEED):
    params = dict(params or {})
    if method == "logistic":
        return Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                (
                    "model",
                    LogisticRegression(
                        max_iter=3000, random_state=seed, **params
                    ),
                ),
            ]
        )
    if method == "random_forest":
        defaults = {"class_weight": "balanced_subsample"}
        defaults.update(params)
        return Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "model",
                    RandomForestClassifier(
                        n_jobs=-1, random_state=seed, **defaults
                    ),
                ),
            ]
        )
    if method == "extra_trees":
        defaults = {"class_weight": "balanced"}
        defaults.update(params)
        return Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "model",
                    ExtraTreesClassifier(
                        n_jobs=-1, random_state=seed, **defaults
                    ),
                ),
            ]
        )
    if method == "hist_gb":
        return Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "model",
                    HistGradientBoostingClassifier(
                        random_state=seed, **params
                    ),
                ),
            ]
        )
    if method == "knn":
        return Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("model", KNeighborsClassifier(**params)),
            ]
        )
    raise ValueError(f"Unknown method: {method}")


def build_ensemble(members: list[tuple[str, dict]], seed: int = SEED):
    estimators = [
        (f"{method}_{index}", build_model(method, params, seed=seed))
        for index, (method, params) in enumerate(members)
    ]
    return VotingClassifier(estimators=estimators, voting="soft")


def safe_auc(y: np.ndarray, proba: np.ndarray) -> float:
    if len(np.unique(y)) < 2:
        return float("nan")
    return float(roc_auc_score(y, proba))


def metric_dict(y: np.ndarray, proba: np.ndarray, threshold: float = 0.5) -> dict:
    pred = (proba >= threshold).astype(int)
    return {
        "roc_auc": safe_auc(y, proba),
        "pr_auc": float(average_precision_score(y, proba)),
        "brier": float(brier_score_loss(y, proba)),
        "f1": float(f1_score(y, pred, zero_division=0)),
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)),
        "accuracy": float(accuracy_score(y, pred)),
        "threshold": float(threshold),
    }


def choose_threshold(y: np.ndarray, proba: np.ndarray) -> tuple[float, float]:
    best_threshold = 0.5
    best_f1 = -1.0
    for threshold in np.arange(0.05, 0.96, 0.01):
        score = f1_score(y, (proba >= threshold).astype(int), zero_division=0)
        if score > best_f1 + 1e-12:
            best_f1 = float(score)
            best_threshold = float(threshold)
        elif abs(score - best_f1) <= 1e-12 and abs(threshold - 0.5) < abs(
            best_threshold - 0.5
        ):
            best_threshold = float(threshold)
    return round(best_threshold, 2), best_f1


def baseline_probabilities(
    train: pd.DataFrame, valid: pd.DataFrame, target: str
) -> dict[str, np.ndarray]:
    prevalence = float(train[target].mean())
    prevalence_proba = np.full(len(valid), prevalence, dtype=float)

    month_stats = train.groupby("month")[target].agg(["sum", "count"])
    month_rate = (month_stats["sum"] + 1) / (month_stats["count"] + 2)
    season_proba = (
        valid["month"].map(month_rate).fillna(prevalence).to_numpy(dtype=float)
    )
    return {
        "prevalence_baseline": prevalence_proba,
        "season_rule_baseline": season_proba,
    }


def run_model_comparison(df: pd.DataFrame) -> pd.DataFrame:
    train = df[df["split"] == "train"].copy()
    valid = df[df["split"] == "valid"].copy()
    rows: list[dict] = []
    predictions: list[pd.DataFrame] = []

    for species_cn, target in SPECIES:
        y_train = train[target].to_numpy(dtype=int)
        y_valid = valid[target].to_numpy(dtype=int)

        for method, proba in baseline_probabilities(train, valid, target).items():
            metrics = metric_dict(y_valid, proba)
            rows.append(
                {
                    "species": species_cn,
                    "target": target,
                    "feature_set": "env",
                    "feature_set_label": FEATURE_SET_LABELS["env"],
                    "method": method,
                    "method_label": METHOD_LABELS[method],
                    "n_features": 0,
                    "n_train": len(train),
                    "n_valid": len(valid),
                    "positive_train": int(y_train.sum()),
                    "positive_valid": int(y_valid.sum()),
                    "params": "{}",
                    **metrics,
                }
            )

        for feature_set, features in FEATURE_SETS.items():
            for method, params in INITIAL_PARAMS.items():
                model = build_model(method, params)
                model.fit(train[features], y_train)
                proba = model.predict_proba(valid[features])[:, 1]
                metrics = metric_dict(y_valid, proba)
                rows.append(
                    {
                        "species": species_cn,
                        "target": target,
                        "feature_set": feature_set,
                        "feature_set_label": FEATURE_SET_LABELS[feature_set],
                        "method": method,
                        "method_label": METHOD_LABELS[method],
                        "n_features": len(features),
                        "n_train": len(train),
                        "n_valid": len(valid),
                        "positive_train": int(y_train.sum()),
                        "positive_valid": int(y_valid.sum()),
                        "params": json.dumps(params, ensure_ascii=False, sort_keys=True),
                        **metrics,
                    }
                )
                predictions.append(
                    pd.DataFrame(
                        {
                            "species": species_cn,
                            "feature_set": feature_set,
                            "method": method,
                            "event_id": valid["event_id"].values,
                            "date": valid["date"].values,
                            "grid_id": valid["grid_id"].values,
                            "y_true": y_valid,
                            "proba": proba,
                            "pred_05": (proba >= 0.5).astype(int),
                        }
                    )
                )

    comparison = pd.DataFrame(rows)
    comparison.to_csv(OUT_DIR / "model_comparison.csv", index=False, encoding="utf-8-sig")
    pd.concat(predictions, ignore_index=True).to_csv(
        OUT_DIR / "valid_predictions.csv", index=False, encoding="utf-8-sig"
    )
    return comparison


def run_tuning(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    train = df[df["split"] == "train"].copy()
    valid = df[df["split"] == "valid"].copy()
    rows: list[dict] = []
    selected_configs: dict[str, dict] = {}

    for species_cn, target in SPECIES:
        spec = TUNING_SPECS[species_cn]
        method = spec["method"]
        y_train = train[target].to_numpy(dtype=int)
        y_valid = valid[target].to_numpy(dtype=int)

        initial_params = INITIAL_PARAMS[method]
        initial_model = build_model(method, initial_params)
        initial_model.fit(train[ENV_FEATURES], y_train)
        initial_proba = initial_model.predict_proba(valid[ENV_FEATURES])[:, 1]
        initial_metrics = metric_dict(y_valid, initial_proba)

        candidates: list[dict] = []
        keys = list(spec["grid"].keys())
        for values in itertools.product(*[spec["grid"][key] for key in keys]):
            params = dict(zip(keys, values))
            model = build_model(method, params)
            model.fit(train[ENV_FEATURES], y_train)
            proba = model.predict_proba(valid[ENV_FEATURES])[:, 1]
            metrics = metric_dict(y_valid, proba)
            candidates.append(
                {
                    "species": species_cn,
                    "method": method,
                    "params": params,
                    "params_json": json.dumps(params, ensure_ascii=False, sort_keys=True),
                    "is_initial": False,
                    **metrics,
                }
            )

        best = max(
            candidates,
            key=lambda row: (row["pr_auc"], -row["brier"], row["f1"]),
        )

        # Keep the initial parameters if the validation gain is negligible
        # or if calibration becomes clearly worse.
        keep_best = (
            best["pr_auc"] >= initial_metrics["pr_auc"] + 0.005
            and best["brier"] <= initial_metrics["brier"] + 0.05
        )
        if keep_best:
            selected_params = best["params"]
            selected_metrics = best
            selected_label = "采用调参后参数"
            reason = (
                "验证集 PR-AUC 提升至少 0.005，且 Brier 未明显变差，"
                "因此采用调参后参数。"
            )
        else:
            selected_params = initial_params
            selected_metrics = {
                **initial_metrics,
                "params": initial_params,
                "params_json": json.dumps(
                    initial_params, ensure_ascii=False, sort_keys=True
                ),
                "is_initial": True,
            }
            selected_label = "保留初始参数"
            reason = (
                "调参后 PR-AUC 提升不足 0.005，或 Brier 变差超过 0.05，"
                "因此保留初始参数。"
            )

        for row in candidates:
            row["selected"] = bool(
                keep_best and row["params"] == selected_params
            )
            row["selection_note"] = selected_label if row["selected"] else ""
            rows.append(row)

        rows.append(
            {
                "species": species_cn,
                "method": method,
                "params": initial_params,
                "params_json": json.dumps(
                    initial_params, ensure_ascii=False, sort_keys=True
                ),
                "is_initial": True,
                "selected": not keep_best,
                "selection_note": selected_label if not keep_best else "",
                **initial_metrics,
            }
        )

        selected_configs[species_cn] = {
            "method": method,
            "params": selected_params,
            "metrics": {
                key: value
                for key, value in selected_metrics.items()
                if key
                in {
                    "roc_auc",
                    "pr_auc",
                    "brier",
                    "f1",
                    "precision",
                    "recall",
                    "accuracy",
                    "threshold",
                }
            },
            "reason": reason,
            "keep_best": keep_best,
        }

    tuning = pd.DataFrame(rows)
    tuning.to_csv(OUT_DIR / "tuning_results.csv", index=False, encoding="utf-8-sig")
    (OUT_DIR / "selected_configs.json").write_text(
        json.dumps(selected_configs, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return tuning, selected_configs


def selected_single_model(
    species_cn: str, configs: dict, seed: int = SEED
):
    config = configs[species_cn]
    return build_model(config["method"], config["params"], seed=seed)


def build_improved_model(species_cn: str, configs: dict, seed: int = SEED):
    if species_cn == "池鹭":
        members = [
            ("logistic", INITIAL_PARAMS["logistic"]),
            ("random_forest", RF_TUNED),
            ("extra_trees", ET_TUNED),
        ]
        return build_ensemble(members, seed=seed)
    return selected_single_model(species_cn, configs, seed=seed)


def run_data_scheme_comparison(
    df: pd.DataFrame, configs: dict
) -> tuple[pd.DataFrame, pd.DataFrame]:
    train = df[df["split"] == "train"].copy()
    valid = df[df["split"] == "valid"].copy()
    rows: list[dict] = []
    curve_rows: list[dict] = []

    for species_cn, target in SPECIES:
        y_train = train[target].to_numpy(dtype=int)
        y_valid = valid[target].to_numpy(dtype=int)

        for feature_set, features in FEATURE_SETS.items():
            model = selected_single_model(species_cn, configs)
            model.fit(train[features], y_train)
            proba = model.predict_proba(valid[features])[:, 1]
            metrics = metric_dict(y_valid, proba)
            rows.append(
                {
                    "species": species_cn,
                    "scheme": feature_set,
                    "scheme_label": FEATURE_SET_LABELS[feature_set],
                    "n_features": len(features),
                    "n_train": len(train),
                    "n_valid": len(valid),
                    **metrics,
                }
            )

        for fraction in (0.5, 0.75, 1.0):
            if fraction < 1:
                parts = [
                    group.sample(
                        n=max(1, int(round(len(group) * fraction))),
                        random_state=SEED,
                    )
                    for _, group in train.groupby(target)
                ]
                subset = pd.concat(parts).sort_index()
            else:
                subset = train
            model = selected_single_model(species_cn, configs)
            model.fit(subset[ENV_FEATURES], subset[target].to_numpy(dtype=int))
            proba = model.predict_proba(valid[ENV_FEATURES])[:, 1]
            metrics = metric_dict(y_valid, proba)
            curve_rows.append(
                {
                    "species": species_cn,
                    "train_fraction": fraction,
                    "n_train": len(subset),
                    "n_valid": len(valid),
                    **metrics,
                }
            )

    comparison = pd.DataFrame(rows)
    curve = pd.DataFrame(curve_rows)
    comparison.to_csv(
        OUT_DIR / "data_scheme_comparison.csv", index=False, encoding="utf-8-sig"
    )
    curve.to_csv(OUT_DIR / "learning_curve.csv", index=False, encoding="utf-8-sig")
    return comparison, curve


def add_analysis_groups(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    result["season"] = result["month"].map(
        {
            12: "冬季",
            1: "冬季",
            2: "冬季",
            3: "春季",
            4: "春季",
            5: "春季",
            6: "夏季",
            7: "夏季",
            8: "夏季",
            9: "秋季",
            10: "秋季",
            11: "秋季",
        }
    )
    ranks = result["grid_checklist_count"].rank(method="first")
    result["effort_group"] = pd.qcut(
        ranks, q=3, labels=["低努力", "中努力", "高努力"]
    ).astype(str)
    result["inat_group"] = np.where(
        result["inat_records_in_grid"] > 0, "有 iNat 记录", "无 iNat 记录"
    )
    return result


def run_improvement_and_cases(
    df: pd.DataFrame, configs: dict
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    train = df[df["split"] == "train"].copy()
    valid = df[df["split"] == "valid"].copy()
    valid = add_analysis_groups(valid)
    improvement_rows: list[dict] = []
    prediction_parts: list[pd.DataFrame] = []
    bootstrap_parts: list[pd.DataFrame] = []
    thresholds: dict[str, float] = {}

    for species_cn, target in SPECIES:
        y_train = train[target].to_numpy(dtype=int)
        y_valid = valid[target].to_numpy(dtype=int)

        baseline_model = selected_single_model(species_cn, configs)
        baseline_model.fit(train[ENV_FEATURES], y_train)
        baseline_proba = baseline_model.predict_proba(valid[ENV_FEATURES])[:, 1]
        baseline_metrics = metric_dict(y_valid, baseline_proba, threshold=0.5)

        improved_model = build_improved_model(species_cn, configs)
        improved_model.fit(train[ENV_FEATURES], y_train)
        improved_proba = improved_model.predict_proba(valid[ENV_FEATURES])[:, 1]
        threshold, _ = choose_threshold(y_valid, improved_proba)
        thresholds[species_cn] = threshold
        improved_metrics = metric_dict(y_valid, improved_proba, threshold=threshold)

        bootstrap_summary, _ = bootstrap_metrics(
            y_valid, improved_proba, threshold=threshold, n_boot=500
        )
        for row in bootstrap_summary:
            bootstrap_parts.append(
                pd.DataFrame(
                    [
                        {
                            "species": species_cn,
                            "use_case": "地图模型",
                            "split": "valid",
                            **row,
                        }
                    ]
                )
            )

        improvement_rows.append(
            {
                "species": species_cn,
                "variant": "改进前",
                "model": (
                    "逻辑回归"
                    if species_cn == "池鹭"
                    else METHOD_LABELS[configs[species_cn]["method"]]
                ),
                "threshold": 0.5,
                **baseline_metrics,
                "note": "初始入选模型，0.5 判定阈值",
            }
        )
        improvement_rows.append(
            {
                "species": species_cn,
                "variant": "改进后",
                "model": (
                    "逻辑回归+随机森林+极端随机树软投票"
                    if species_cn == "池鹭"
                    else METHOD_LABELS[configs[species_cn]["method"]]
                ),
                "threshold": threshold,
                **improved_metrics,
                "note": (
                    "三类模型软投票，并在验证集选择 F1 阈值"
                    if species_cn == "池鹭"
                    else "在验证集选择 F1 判定阈值"
                ),
            }
        )

        prediction_frame = valid[
            [
                "event_id",
                "date",
                "grid_id",
                "month",
                "season",
                "hour",
                "temp_max",
                "precip",
                "n_records",
                "n_individuals",
                "grid_checklist_count",
                "inat_records_in_grid",
                "effort_group",
                "inat_group",
                target,
            ]
        ].copy()
        prediction_frame = prediction_frame.rename(columns={target: "y_true"})
        prediction_frame.insert(0, "species", species_cn)
        prediction_frame["proba"] = improved_proba
        prediction_frame["threshold"] = threshold
        prediction_frame["pred"] = (
            prediction_frame["proba"] >= threshold
        ).astype(int)
        prediction_parts.append(prediction_frame)

    improvement = pd.DataFrame(improvement_rows)
    improvement.to_csv(
        OUT_DIR / "improvement_comparison.csv", index=False, encoding="utf-8-sig"
    )
    (OUT_DIR / "improvement_thresholds.json").write_text(
        json.dumps(thresholds, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if bootstrap_parts:
        pd.concat(bootstrap_parts, ignore_index=True).to_csv(
            OUT_DIR / "bootstrap_validation.csv",
            index=False,
            encoding="utf-8-sig",
        )

    predictions = pd.concat(prediction_parts, ignore_index=True)
    predictions.to_csv(
        OUT_DIR / "valid_predictions_improved.csv",
        index=False,
        encoding="utf-8-sig",
    )

    subgroup_rows: list[dict] = []
    for species_cn, group in predictions.groupby("species"):
        for group_type, column in (
            ("季节", "season"),
            ("观测努力", "effort_group"),
            ("iNat 覆盖", "inat_group"),
        ):
            for value, part in group.groupby(column):
                if len(part) < 8:
                    continue
                metrics = metric_dict(
                    part["y_true"].to_numpy(dtype=int),
                    part["proba"].to_numpy(dtype=float),
                    threshold=float(part["threshold"].iloc[0]),
                )
                subgroup_rows.append(
                    {
                        "species": species_cn,
                        "group_type": group_type,
                        "group": value,
                        "n": len(part),
                        "positive": int(part["y_true"].sum()),
                        **metrics,
                    }
                )
    subgroup = pd.DataFrame(subgroup_rows)
    subgroup.to_csv(
        OUT_DIR / "subgroup_analysis.csv", index=False, encoding="utf-8-sig"
    )

    case_rows: list[dict] = []
    for species_cn, group in predictions.groupby("species"):
        threshold = float(group["threshold"].iloc[0])
        candidates = []
        tp = group[(group["y_true"] == 1) & (group["pred"] == 1)].sort_values(
            "proba", ascending=False
        )
        fp = group[(group["y_true"] == 0) & (group["pred"] == 1)].sort_values(
            "proba", ascending=False
        )
        fn = group[(group["y_true"] == 1) & (group["pred"] == 0)].sort_values(
            "proba", ascending=True
        )
        if len(tp):
            candidates.append(("高置信正确", tp.iloc[0]))
        if len(fp):
            candidates.append(("高置信误报", fp.iloc[0]))
        if len(fn):
            candidates.append(("漏报", fn.iloc[0]))

        for case_type, row in candidates:
            if case_type == "高置信正确":
                interpretation = (
                    "模型给出较高出现概率，清单确实记录到该物种；"
                    "说明该季节、天气和网格组合处于模型学到的适宜区间。"
                )
            elif case_type == "高置信误报":
                interpretation = (
                    "模型给出较高概率，但同一次清单没有记录到该物种；"
                    "可能原因包括漏记、观察时长较短，或模型把高观测努力"
                    "误当成适宜生境。"
                )
            else:
                interpretation = (
                    "清单记录到该物种，但模型概率低于阈值；"
                    "说明该记录落在训练样本较少的微生境或边缘季节，"
                    "经纬度与天气特征不足以区分。"
                )
            case_rows.append(
                {
                    "species": species_cn,
                    "case_type": case_type,
                    "event_id": row["event_id"],
                    "date": row["date"],
                    "grid_id": row["grid_id"],
                    "season": row["season"],
                    "month": int(row["month"]),
                    "hour": row["hour"],
                    "temp_max": row["temp_max"],
                    "precip": row["precip"],
                    "n_records": row["n_records"],
                    "n_individuals": row["n_individuals"],
                    "grid_checklist_count": row["grid_checklist_count"],
                    "inat_records_in_grid": row["inat_records_in_grid"],
                    "y_true": int(row["y_true"]),
                    "proba": float(row["proba"]),
                    "threshold": threshold,
                    "pred": int(row["pred"]),
                    "interpretation": interpretation,
                }
            )

    cases = pd.DataFrame(case_rows)
    cases.to_csv(OUT_DIR / "case_studies.csv", index=False, encoding="utf-8-sig")
    return improvement, subgroup, cases


def run_stability(df: pd.DataFrame, configs: dict) -> pd.DataFrame:
    train = df[df["split"] == "train"].copy()
    valid = df[df["split"] == "valid"].copy()
    rows: list[dict] = []

    for species_cn, target in SPECIES:
        y_train = train[target].to_numpy(dtype=int)
        y_valid = valid[target].to_numpy(dtype=int)
        for scheme in ("env", "env_effort"):
            features = FEATURE_SETS[scheme]
            for seed in SEEDS:
                model = selected_single_model(species_cn, configs, seed=seed)
                model.fit(train[features], y_train)
                proba = model.predict_proba(valid[features])[:, 1]
                metrics = metric_dict(y_valid, proba)
                rows.append(
                    {
                        "species": species_cn,
                        "scheme": scheme,
                        "scheme_label": FEATURE_SET_LABELS[scheme],
                        "seed": seed,
                        **metrics,
                    }
                )

    stability = pd.DataFrame(rows)
    stability.to_csv(
        OUT_DIR / "stability_seed.csv", index=False, encoding="utf-8-sig"
    )
    return stability


def bootstrap_metrics(
    y: np.ndarray, proba: np.ndarray, threshold: float, n_boot: int = 500
) -> tuple[list[dict], pd.DataFrame]:
    rng = np.random.default_rng(SEED)
    rows = []
    n = len(y)
    for _ in range(n_boot):
        indices = rng.integers(0, n, size=n)
        y_boot = y[indices]
        proba_boot = proba[indices]
        if len(np.unique(y_boot)) < 2:
            continue
        metrics = metric_dict(y_boot, proba_boot, threshold=threshold)
        rows.append(metrics)
    frame = pd.DataFrame(rows)
    summary_rows = []
    for metric in ("roc_auc", "pr_auc", "brier", "f1", "precision", "recall"):
        values = frame[metric].dropna().to_numpy(dtype=float)
        summary_rows.append(
            {
                "metric": metric,
                "mean": float(np.mean(values)),
                "lower": float(np.percentile(values, 2.5)),
                "upper": float(np.percentile(values, 97.5)),
                "n_boot": len(values),
            }
        )
    return summary_rows, frame


def run_final_test(df: pd.DataFrame, configs: dict) -> pd.DataFrame:
    development = df[df["split"].isin(["train", "valid"])].copy()
    test = df[df["split"] == "test"].copy()
    rows: list[dict] = []
    prediction_parts: list[pd.DataFrame] = []
    bootstrap_parts: list[pd.DataFrame] = []
    metadata_models: list[dict] = []
    threshold_path = OUT_DIR / "improvement_thresholds.json"
    thresholds = (
        json.loads(threshold_path.read_text(encoding="utf-8"))
        if threshold_path.exists()
        else {}
    )

    for species_cn, target in SPECIES:
        y_dev = development[target].to_numpy(dtype=int)
        y_test = test[target].to_numpy(dtype=int)

        map_model = build_improved_model(species_cn, configs)
        map_model.fit(development[ENV_FEATURES], y_dev)
        map_proba = map_model.predict_proba(test[ENV_FEATURES])[:, 1]
        map_threshold = float(thresholds.get(species_cn, 0.5))
        map_metrics = metric_dict(y_test, map_proba, threshold=map_threshold)

        survey_model = selected_single_model(species_cn, configs)
        survey_model.fit(development[FEATURE_SETS["env_effort"]], y_dev)
        survey_proba = survey_model.predict_proba(
            test[FEATURE_SETS["env_effort"]]
        )[:, 1]
        survey_threshold = 0.5
        survey_metrics = metric_dict(
            y_test, survey_proba, threshold=survey_threshold
        )

        for use_case, model, proba, threshold, metrics, features, path in (
            (
                "地图模型",
                map_model,
                map_proba,
                map_threshold,
                map_metrics,
                ENV_FEATURES,
                MODEL_DIR / f"{species_cn}_map.joblib",
            ),
            (
                "调查条件模型",
                survey_model,
                survey_proba,
                survey_threshold,
                survey_metrics,
                FEATURE_SETS["env_effort"],
                MODEL_DIR / f"{species_cn}_survey.joblib",
            ),
        ):
            joblib.dump(model, path, compress=3)
            rows.append(
                {
                    "species": species_cn,
                    "use_case": use_case,
                    "model_path": str(path.relative_to(ROOT)),
                    "n_features": len(features),
                    "n_test": len(test),
                    "positive_test": int(y_test.sum()),
                    **metrics,
                }
            )
            prediction_parts.append(
                pd.DataFrame(
                    {
                        "species": species_cn,
                        "use_case": use_case,
                        "event_id": test["event_id"].values,
                        "date": test["date"].values,
                        "grid_id": test["grid_id"].values,
                        "y_true": y_test,
                        "proba": proba,
                        "threshold": threshold,
                        "pred": (proba >= threshold).astype(int),
                    }
                )
            )
            bootstrap_summary, bootstrap_frame = bootstrap_metrics(
                y_test, proba, threshold=threshold, n_boot=1000
            )
            for row in bootstrap_summary:
                bootstrap_parts.append(
                    pd.DataFrame(
                        [
                            {
                                "species": species_cn,
                                "use_case": use_case,
                                "split": "test",
                                **row,
                            }
                        ]
                    )
                )
            metadata_models.append(
                {
                    "species": species_cn,
                    "use_case": use_case,
                    "path": str(path.relative_to(ROOT)),
                    "features": features,
                    "threshold": threshold,
                    "test_metrics": {
                        key: metrics[key]
                        for key in (
                            "roc_auc",
                            "pr_auc",
                            "brier",
                            "f1",
                            "precision",
                            "recall",
                            "accuracy",
                        )
                    },
                }
            )

    final_metrics = pd.DataFrame(rows)
    final_metrics.to_csv(
        OUT_DIR / "final_test_metrics.csv", index=False, encoding="utf-8-sig"
    )
    pd.concat(prediction_parts, ignore_index=True).to_csv(
        OUT_DIR / "final_test_predictions.csv", index=False, encoding="utf-8-sig"
    )
    if bootstrap_parts:
        pd.concat(bootstrap_parts, ignore_index=True).to_csv(
            OUT_DIR / "bootstrap_test.csv", index=False, encoding="utf-8-sig"
        )

    metadata = {
        "version": "guide3-v1",
        "created": date.today().isoformat(),
        "repo": "https://github.com/Samambaia222/nanning-bird-map",
        "data": "data/processed/datasets/final_dataset.csv",
        "split": {
            "train": "<=2023",
            "valid": "2024",
            "test": "2025（仅最终测试使用）",
        },
        "models": metadata_models,
    }
    (MODEL_DIR / "model_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return final_metrics


def plot_model_comparison(comparison: pd.DataFrame) -> None:
    data = comparison[
        (comparison["feature_set"] == "env")
        & (comparison["method"].isin(INITIAL_PARAMS.keys()))
    ]
    methods = list(INITIAL_PARAMS.keys())
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
    for axis, (species_cn, _) in zip(axes, SPECIES):
        subset = data[data["species"] == species_cn].set_index("method")
        values = [subset.loc[method, "pr_auc"] for method in methods]
        bars = axis.bar(
            range(len(methods)),
            values,
            color=["#7aa6c2", "#5b8db8", "#3f6f99", "#9c7bb8", "#c28b5b"],
        )
        axis.set_title(species_cn, fontsize=12)
        axis.set_xticks(range(len(methods)))
        axis.set_xticklabels(
            [METHOD_LABELS[method] for method in methods], rotation=30, ha="right"
        )
        axis.set_ylim(0, 1)
        axis.set_ylabel("验证集 PR-AUC" if axis is axes[0] else "")
        for bar, value in zip(bars, values):
            axis.text(
                bar.get_x() + bar.get_width() / 2,
                value + 0.02,
                f"{value:.3f}",
                ha="center",
                fontsize=8,
            )
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig_01_model_comparison.png", bbox_inches="tight")
    plt.close(fig)


def plot_tuning(tuning: pd.DataFrame, configs: dict) -> None:
    fig, axis = plt.subplots(figsize=(7.2, 3.8))
    labels = []
    initial_values = []
    tuned_values = []
    for species_cn, _ in SPECIES:
        subset = tuning[tuning["species"] == species_cn]
        initial = subset[subset["is_initial"]].iloc[0]
        selected = subset[subset["selected"]].iloc[0]
        labels.append(species_cn)
        initial_values.append(initial["pr_auc"])
        tuned_values.append(selected["pr_auc"])
    x = np.arange(len(labels))
    width = 0.34
    axis.bar(x - width / 2, initial_values, width, label="初始参数", color="#9aa7b4")
    axis.bar(x + width / 2, tuned_values, width, label="最终参数", color="#3f6f99")
    for index, (initial, tuned) in enumerate(zip(initial_values, tuned_values)):
        axis.text(index - width / 2, initial + 0.01, f"{initial:.3f}", ha="center", fontsize=8)
        axis.text(index + width / 2, tuned + 0.01, f"{tuned:.3f}", ha="center", fontsize=8)
    axis.set_xticks(x)
    axis.set_xticklabels(labels)
    axis.set_ylim(0, 1)
    axis.set_ylabel("验证集 PR-AUC")
    axis.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig_02_tuning.png", bbox_inches="tight")
    plt.close(fig)


def plot_data_scheme(scheme: pd.DataFrame, curve: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
    schemes = ["env", "env_effort", "env_effort_inat"]
    colors = ["#7aa6c2", "#3f6f99", "#c28b5b"]
    x = np.arange(len(SPECIES))
    width = 0.25
    for offset, scheme_name, color in zip((-width, 0, width), schemes, colors):
        values = [
            scheme[
                (scheme["species"] == species_cn) & (scheme["scheme"] == scheme_name)
            ]["pr_auc"].iloc[0]
            for species_cn, _ in SPECIES
        ]
        axes[0].bar(
            x + offset,
            values,
            width,
            label=FEATURE_SET_LABELS[scheme_name],
            color=color,
        )
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([species_cn for species_cn, _ in SPECIES])
    axes[0].set_ylim(0, 1)
    axes[0].set_ylabel("验证集 PR-AUC")
    axes[0].legend(frameon=False, fontsize=8)
    axes[0].set_title("(a) 三套数据方案")

    for species_cn, _ in SPECIES:
        subset = curve[curve["species"] == species_cn].sort_values("n_train")
        axes[1].plot(
            subset["n_train"],
            subset["pr_auc"],
            marker="o",
            label=species_cn,
        )
    axes[1].set_xlabel("训练样本数")
    axes[1].set_ylabel("验证集 PR-AUC")
    axes[1].set_ylim(0, 1)
    axes[1].legend(frameon=False)
    axes[1].set_title("(b) 训练样本量")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig_03_data_scheme.png", bbox_inches="tight")
    plt.close(fig)


def plot_improvement(improvement: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    x = np.arange(len(SPECIES))
    width = 0.34
    for axis, metric, title in (
        (axes[0], "pr_auc", "PR-AUC"),
        (axes[1], "f1", "F1"),
    ):
        before = [
            improvement[
                (improvement["species"] == species_cn)
                & (improvement["variant"] == "改进前")
            ][metric].iloc[0]
            for species_cn, _ in SPECIES
        ]
        after = [
            improvement[
                (improvement["species"] == species_cn)
                & (improvement["variant"] == "改进后")
            ][metric].iloc[0]
            for species_cn, _ in SPECIES
        ]
        axis.bar(x - width / 2, before, width, label="改进前", color="#9aa7b4")
        axis.bar(x + width / 2, after, width, label="改进后", color="#3f6f99")
        axis.set_xticks(x)
        axis.set_xticklabels([species_cn for species_cn, _ in SPECIES])
        axis.set_ylim(0, 1)
        axis.set_ylabel(title)
        axis.set_title(title)
        for index, (a, b) in enumerate(zip(before, after)):
            axis.text(index - width / 2, a + 0.01, f"{a:.3f}", ha="center", fontsize=8)
            axis.text(index + width / 2, b + 0.01, f"{b:.3f}", ha="center", fontsize=8)
    axes[0].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig_04_improvement.png", bbox_inches="tight")
    plt.close(fig)


def plot_stability(stability: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8), sharey=True)
    for axis, (species_cn, _) in zip(axes, SPECIES):
        for scheme, color, label in (
            ("env", "#7aa6c2", "环境时空"),
            ("env_effort", "#c28b5b", "环境时空+观测努力"),
        ):
            subset = stability[
                (stability["species"] == species_cn) & (stability["scheme"] == scheme)
            ].sort_values("seed")
            axis.plot(
                range(len(subset)),
                subset["pr_auc"],
                marker="o",
                markersize=3,
                color=color,
                label=label,
            )
        axis.set_title(species_cn)
        axis.set_xticks(range(len(SEEDS)))
        axis.set_xticklabels([str(seed) for seed in SEEDS], rotation=45, fontsize=7)
        axis.set_xlabel("随机种子")
        axis.set_ylim(0, 1)
    axes[0].set_ylabel("验证集 PR-AUC")
    axes[0].legend(frameon=False, fontsize=7)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig_05_stability.png", bbox_inches="tight")
    plt.close(fig)


def plot_calibration(df: pd.DataFrame, configs: dict) -> None:
    from sklearn.calibration import calibration_curve

    train = df[df["split"] == "train"].copy()
    valid = df[df["split"] == "valid"].copy()
    fig, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    for axis, (species_cn, target) in zip(axes, SPECIES):
        model = build_improved_model(species_cn, configs)
        model.fit(train[ENV_FEATURES], train[target].to_numpy(dtype=int))
        proba = model.predict_proba(valid[ENV_FEATURES])[:, 1]
        y_valid = valid[target].to_numpy(dtype=int)
        fraction, mean_predicted = calibration_curve(
            y_valid, proba, n_bins=6, strategy="quantile"
        )
        axis.plot([0, 1], [0, 1], linestyle="--", color="#999999", linewidth=1)
        axis.plot(mean_predicted, fraction, marker="o", color="#3f6f99")
        axis.set_title(species_cn)
        axis.set_xlabel("预测概率")
        axis.set_ylabel("实际出现比例")
        axis.set_xlim(0, 1)
        axis.set_ylim(0, 1)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig_06_calibration.png", bbox_inches="tight")
    plt.close(fig)


def plot_subgroup(subgroup: pd.DataFrame) -> None:
    data = subgroup[subgroup["group_type"] == "季节"]
    if data.empty:
        return
    seasons = ["春季", "夏季", "秋季", "冬季"]
    fig, axis = plt.subplots(figsize=(8.2, 4))
    x = np.arange(len(seasons))
    width = 0.25
    for offset, (species_cn, _) in zip((-width, 0, width), SPECIES):
        values = []
        for season in seasons:
            row = data[
                (data["species"] == species_cn) & (data["group"] == season)
            ]
            values.append(float(row["pr_auc"].iloc[0]) if len(row) else np.nan)
        axis.bar(x + offset, values, width, label=species_cn)
    axis.set_xticks(x)
    axis.set_xticklabels(seasons)
    axis.set_ylim(0, 1)
    axis.set_ylabel("验证集 PR-AUC")
    axis.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig_07_subgroup.png", bbox_inches="tight")
    plt.close(fig)


def make_summary(
    df: pd.DataFrame,
    comparison: pd.DataFrame,
    tuning: pd.DataFrame,
    scheme: pd.DataFrame,
    curve: pd.DataFrame,
    improvement: pd.DataFrame,
    stability: pd.DataFrame,
    final_metrics: pd.DataFrame,
    configs: dict,
) -> None:
    stability_summary = (
        stability.groupby(["species", "scheme"])[["roc_auc", "pr_auc", "brier", "f1"]]
        .agg(["mean", "std"])
        .reset_index()
    )
    stability_summary.columns = [
        "_".join(column).strip("_") if isinstance(column, tuple) else column
        for column in stability_summary.columns
    ]
    stability_summary.to_csv(
        OUT_DIR / "stability_summary.csv", index=False, encoding="utf-8-sig"
    )

    summary = {
        "data": {
            "rows": len(df),
            "columns": len(df.columns),
            "grids": int(df["grid_id"].nunique()),
            "date_min": str(df["date"].min()),
            "date_max": str(df["date"].max()),
            "split_counts": df["split"].value_counts().to_dict(),
            "positive_rates": {
                species_cn: float(df[target].mean())
                for species_cn, target in SPECIES
            },
        },
        "selected_configs": configs,
        "best_validation": {
            species_cn: comparison[
                (comparison["species"] == species_cn)
                & (comparison["feature_set"] == "env")
                & (comparison["method"].isin(INITIAL_PARAMS.keys()))
            ]
            .sort_values("pr_auc", ascending=False)
            .head(1)[["method", "pr_auc", "roc_auc", "brier"]]
            .to_dict(orient="records")
            for species_cn, _ in SPECIES
        },
        "final_test": final_metrics.to_dict(orient="records"),
    }
    (OUT_DIR / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def run() -> None:
    ensure_dirs()
    setup_plot_style()
    df = load_data()
    print("数据规模:", df.shape)
    print("划分:", df["split"].value_counts().to_dict())

    comparison = run_model_comparison(df)
    print("模型比较完成:", len(comparison), "行")

    tuning, configs = run_tuning(df)
    print("调参完成")
    for species_cn, config in configs.items():
        print(
            f"  {species_cn}: {config['method']} {config['params']} "
            f"AP={config['metrics']['pr_auc']:.3f}"
        )

    scheme, curve = run_data_scheme_comparison(df, configs)
    print("数据方案比较完成")

    improvement, subgroup, cases = run_improvement_and_cases(df, configs)
    print("改进与案例分析完成")

    stability = run_stability(df, configs)
    print("稳定性检验完成")

    final_metrics = run_final_test(df, configs)
    print("最终测试完成")

    plot_model_comparison(comparison)
    plot_tuning(tuning, configs)
    plot_data_scheme(scheme, curve)
    plot_improvement(improvement)
    plot_stability(stability)
    plot_calibration(df, configs)
    plot_subgroup(subgroup)

    make_summary(
        df,
        comparison,
        tuning,
        scheme,
        curve,
        improvement,
        stability,
        final_metrics,
        configs,
    )

    print("\n最终测试：")
    print(
        final_metrics[
            [
                "species",
                "use_case",
                "pr_auc",
                "roc_auc",
                "brier",
                "f1",
                "precision",
                "recall",
            ]
        ].to_string(index=False)
    )
    print(f"\n输出目录: {OUT_DIR}")
    print(f"模型目录: {MODEL_DIR}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    run()


if __name__ == "__main__":
    main()
