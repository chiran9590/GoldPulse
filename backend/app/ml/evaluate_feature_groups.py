from pathlib import Path
import numpy as np
import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.dummy import DummyRegressor, DummyClassifier
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    accuracy_score,
    balanced_accuracy_score,
    roc_auc_score,
)

from xgboost import XGBRegressor, XGBClassifier

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_FILE = BASE_DIR / "data" / "historical_gold_features.csv"
OUTPUT_FILE = BASE_DIR / "data" / "feature_group_results.csv"

TARGETS = {
    "next_day": ("next_day_return_pct", "next_day_up", 1),
    "next_week": ("next_week_return_pct", "next_week_up", 5),
}

MACRO_FEATURES = [
    "fed_funds_rate",
    "fed_funds_change",
    "us_cpi",
    "cpi_change_pct",
    "cpi_yoy",
    "cpi_yoy_change",
    "unemployment_rate",
    "unemployment_change",
    "nonfarm_payrolls",
    "payrolls_change",
    "us_10y_yield",
    "us_10y_yield_change",
]

TARGET_COLUMNS = [
    "next_day_return_pct",
    "next_week_return_pct",
    "next_day_up",
    "next_week_up",
]


def get_feature_groups(columns):
    gold = [c for c in columns if c.startswith("gold_")]
    dxy = [c for c in columns if c.startswith("dxy_")]
    macro = [c for c in MACRO_FEATURES if c in columns]
    regime = [c for c in columns if c.startswith("regime_")]

    return {
        "gold_only": gold,
        "gold_dxy": gold + dxy,
        "gold_dxy_macro": gold + dxy + macro,
        "gold_dxy_macro_regime": gold + dxy + macro + regime,
    }


def get_models(task):
    if task == "regression":
        return {
            "baseline": DummyRegressor(strategy="median"),
            "random_forest": RandomForestRegressor(
                n_estimators=300,
                max_depth=10,
                min_samples_leaf=5,
                random_state=42,
                n_jobs=-1,
            ),
            "xgboost": XGBRegressor(
                n_estimators=350,
                max_depth=4,
                learning_rate=0.03,
                subsample=0.8,
                colsample_bytree=0.8,
                reg_lambda=2,
                objective="reg:squarederror",
                random_state=42,
                n_jobs=-1,
            ),
        }

    return {
        "baseline": DummyClassifier(strategy="most_frequent"),
        "random_forest": RandomForestClassifier(
            n_estimators=300,
            max_depth=10,
            min_samples_leaf=5,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        ),
        "xgboost": XGBClassifier(
            n_estimators=350,
            max_depth=4,
            learning_rate=0.03,
            subsample=0.8,
            colsample_bytree=0.8,
            reg_lambda=2,
            eval_metric="logloss",
            random_state=42,
            n_jobs=-1,
        ),
    }


def evaluate(task, model, x_val, y_val):
    predictions = model.predict(x_val)

    if task == "regression":
        return {
            "mae": mean_absolute_error(y_val, predictions),
            "rmse": np.sqrt(mean_squared_error(y_val, predictions)),
            "directional_accuracy": accuracy_score(
                np.asarray(y_val) > 0,
                predictions > 0,
            ),
        }

    probabilities = model.predict_proba(x_val)[:, 1]

    return {
        "accuracy": accuracy_score(y_val, predictions),
        "balanced_accuracy": balanced_accuracy_score(y_val, predictions),
        "roc_auc": (
            roc_auc_score(y_val, probabilities)
            if y_val.nunique() == 2 else np.nan
        ),
    }


def main():
    print("Loading feature dataset...", flush=True)

    df = pd.read_csv(DATA_FILE, parse_dates=["date"])

    features = [
        c for c in df.columns
        if c not in TARGET_COLUMNS + ["date"]
    ]

    groups = get_feature_groups(features)

    print("\nFEATURE GROUPS")
    for name, columns in groups.items():
        print(f"{name}: {len(columns)} features")
        print(columns)

    results = []

    for horizon, (reg_target, cls_target, gap) in TARGETS.items():
        for task, target in [
            ("regression", reg_target),
            ("classification", cls_target),
        ]:
            data = df.dropna(subset=[target]).reset_index(drop=True)

            n = len(data)
            train_end = int(n * 0.70)
            val_end = int(n * 0.85)

            train_idx = np.arange(0, train_end - gap)
            val_idx = np.arange(train_end + gap, val_end - gap)

            y_train = data.iloc[train_idx][target]
            y_val = data.iloc[val_idx][target]

            print(f"\n{'=' * 60}")
            print(f"{horizon.upper()} | {task.upper()}")
            print(
                "Validation:",
                data.iloc[val_idx]["date"].min(),
                "to",
                data.iloc[val_idx]["date"].max(),
            )

            for group_name, group_features in groups.items():
                x_train = data.iloc[train_idx][group_features]
                x_val = data.iloc[val_idx][group_features]

                for model_name, estimator in get_models(task).items():
                    pipeline = Pipeline([
                        ("imputer", SimpleImputer(strategy="median")),
                        ("model", estimator),
                    ])

                    pipeline.fit(x_train, y_train)
                    metrics = evaluate(task, pipeline, x_val, y_val)

                    row = {
                        "horizon": horizon,
                        "task": task,
                        "feature_group": group_name,
                        "feature_count": len(group_features),
                        "model": model_name,
                        **metrics,
                    }

                    results.append(row)

                    print(
                        f"{group_name:18} | "
                        f"{model_name:14} | "
                        + " | ".join(
                            f"{key}: {value:.4f}"
                            for key, value in metrics.items()
                        ),
                        flush=True,
                    )

    result_df = pd.DataFrame(results)
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    result_df.to_csv(OUTPUT_FILE, index=False)

    print("\nRESULTS SAVED:", OUTPUT_FILE)
    print("\nFULL COMPARISON")
    print(result_df.to_string(index=False))


if __name__ == "__main__":
    main()
