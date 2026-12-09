
from pathlib import Path
import joblib
import numpy as np
import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, balanced_accuracy_score, roc_auc_score

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_FILE = BASE_DIR / "data" / "historical_gold_features.csv"
RESULT_FILE = BASE_DIR / "data" / "walk_forward_regime_results.csv"
HOLDOUT_FILE = BASE_DIR / "data" / "walk_forward_regime_holdout.csv"
MODEL_DIR = BASE_DIR / "models"

FOLDS = [
    ("2011-01-01", "2014-12-31"),
    ("2015-01-01", "2018-12-31"),
    ("2019-01-01", "2022-12-31"),
]

WINDOWS = ["expanding", "rolling_10y", "rolling_5y"]

TARGETS = {
    "next_day": {
        "target": "next_day_up",
        "gap": 1,
        "feature_groups": ["gold_only", "gold_regime"],
    },
    "next_week": {
        "target": "next_week_up",
        "gap": 5,
        "feature_groups": [
            "gold_dxy_macro",
            "gold_dxy_macro_regime",
        ],
    },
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


def build_features(columns):
    gold = [c for c in columns if c.startswith("gold_")]
    dxy = [c for c in columns if c.startswith("dxy_")]
    macro = [c for c in MACRO_FEATURES if c in columns]
    regime = [c for c in columns if c.startswith("regime_")]

    return {
        "gold_only": gold,
        "gold_regime": gold + regime,
        "gold_dxy_macro": gold + dxy + macro,
        "gold_dxy_macro_regime": gold + dxy + macro + regime,
    }


def build_model():
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("model", RandomForestClassifier(
            n_estimators=300,
            max_depth=10,
            min_samples_leaf=5,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )),
    ])


def get_metrics(model, x, y):
    predictions = model.predict(x)
    probabilities = model.predict_proba(x)[:, 1]

    return {
        "accuracy": accuracy_score(y, predictions),
        "balanced_accuracy": balanced_accuracy_score(y, predictions),
        "roc_auc": (
            roc_auc_score(y, probabilities)
            if y.nunique() == 2 else np.nan
        ),
    }


def get_training_data(data, validation_start, window, gap):
    train = data[data["date"] < validation_start].copy()

    if window == "rolling_10y":
        lower_bound = validation_start - pd.DateOffset(years=10)
        train = train[train["date"] >= lower_bound]

    elif window == "rolling_5y":
        lower_bound = validation_start - pd.DateOffset(years=5)
        train = train[train["date"] >= lower_bound]

    if len(train) > gap:
        train = train.iloc[:-gap]
    else:
        train = train.iloc[0:0]

    return train


def evaluate_fold(
    df,
    horizon,
    target,
    gap,
    feature_group,
    features,
    window,
    start,
    end,
):
    validation_start = pd.Timestamp(start)
    validation_end = pd.Timestamp(end)

    data = df.dropna(subset=[target]).copy()

    train = get_training_data(
        data,
        validation_start,
        window,
        gap,
    )

    validation = data[
        (data["date"] >= validation_start)
        & (data["date"] <= validation_end)
    ].copy()

    if len(validation) > gap:
        validation = validation.iloc[:-gap]

    if train.empty or validation.empty:
        print("Skipping empty fold:", horizon, feature_group, window)
        return None

    x_train = train[features]
    y_train = train[target].astype(int)

    x_val = validation[features]
    y_val = validation[target].astype(int)

    model = build_model()
    model.fit(x_train, y_train)

    baseline = DummyClassifier(strategy="most_frequent")
    baseline.fit(x_train, y_train)

    model_metrics = get_metrics(model, x_val, y_val)
    baseline_metrics = get_metrics(baseline, x_val, y_val)

    print(
        f"{horizon:10} | {feature_group:24} | "
        f"{window:12} | {start[:4]}-{end[:4]} | "
        f"AUC: {model_metrics['roc_auc']:.4f} | "
        f"Baseline: {baseline_metrics['roc_auc']:.4f}"
    )

    return {
        "horizon": horizon,
        "feature_group": feature_group,
        "window": window,
        "validation_start": start,
        "validation_end": end,
        "train_rows": len(train),
        "validation_rows": len(validation),
        "feature_count": len(features),
        **{f"model_{k}": v for k, v in model_metrics.items()},
        **{f"baseline_{k}": v for k, v in baseline_metrics.items()},
    }


def main():
    print("Loading historical features...", flush=True)

    df = pd.read_csv(DATA_FILE, parse_dates=["date"])
    df = df.sort_values("date").reset_index(drop=True)

    columns = [
        c for c in df.columns
        if c not in TARGET_COLUMNS + ["date"]
    ]

    feature_groups = build_features(columns)

    print("\nDATASET")
    print("Rows:", len(df))
    print("Date range:", df["date"].min(), "to", df["date"].max())

    for name, features in feature_groups.items():
        print(f"{name}: {len(features)} features")

        if not features:
            raise ValueError(f"No features found for {name}")

    results = []

    print("\nREGIME-AWARE WALK-FORWARD VALIDATION")
    print("-" * 140)

    for horizon, config in TARGETS.items():
        target = config["target"]
        gap = config["gap"]

        for feature_group in config["feature_groups"]:
            features = feature_groups[feature_group]

            for window in WINDOWS:
                for start, end in FOLDS:
                    result = evaluate_fold(
                        df,
                        horizon,
                        target,
                        gap,
                        feature_group,
                        features,
                        window,
                        start,
                        end,
                    )

                    if result:
                        results.append(result)

    if not results:
        raise RuntimeError("No validation results were generated.")

    results_df = pd.DataFrame(results)
    RESULT_FILE.parent.mkdir(parents=True, exist_ok=True)
    results_df.to_csv(RESULT_FILE, index=False)

    summary = results_df.groupby(
        ["horizon", "feature_group", "window"]
    )[
        [
            "model_accuracy",
            "model_balanced_accuracy",
            "model_roc_auc",
            "baseline_accuracy",
            "baseline_balanced_accuracy",
            "baseline_roc_auc",
        ]
    ].mean().reset_index()

    print("\nAVERAGE VALIDATION PERFORMANCE")
    print("-" * 140)
    print(summary.to_string(index=False))

    selected = {}

    print("\nSELECTED TRAINING WINDOWS")
    print("-" * 100)

    for horizon, config in TARGETS.items():
        for feature_group in config["feature_groups"]:
            group_results = summary[
                (summary["horizon"] == horizon)
                & (summary["feature_group"] == feature_group)
            ]

            best = group_results.sort_values(
                ["model_roc_auc", "model_balanced_accuracy"],
                ascending=False,
            ).iloc[0]

            selected[(horizon, feature_group)] = best["window"]

            print(
                f"{horizon} | {feature_group} | "
                f"{best['window']} | "
                f"AUC: {best['model_roc_auc']:.4f} | "
                f"Balanced accuracy: "
                f"{best['model_balanced_accuracy']:.4f}"
            )

    print("\nFINAL HOLDOUT COMPARISON: 2023-2026")
    print("-" * 120)

    test_start = pd.Timestamp("2023-01-01")
    test_end = pd.Timestamp("2026-12-31")

    holdout_results = []

    for horizon, config in TARGETS.items():
        target = config["target"]
        gap = config["gap"]

        data = df.dropna(subset=[target]).copy()

        for feature_group in config["feature_groups"]:
            features = feature_groups[feature_group]
            window = selected[(horizon, feature_group)]

            train = get_training_data(
                data,
                test_start,
                window,
                gap,
            )

            test = data[
                (data["date"] >= test_start)
                & (data["date"] <= test_end)
            ].copy()

            if (df["date"] > test_end).any() and len(test) > gap:
                test = test.iloc[:-gap]

            if train.empty or test.empty:
                print("Skipping empty holdout:", horizon, feature_group)
                continue

            x_train = train[features]
            y_train = train[target].astype(int)

            x_test = test[features]
            y_test = test[target].astype(int)

            model = build_model()
            model.fit(x_train, y_train)

            baseline = DummyClassifier(strategy="most_frequent")
            baseline.fit(x_train, y_train)

            model_metrics = get_metrics(model, x_test, y_test)
            baseline_metrics = get_metrics(baseline, x_test, y_test)

            print(f"\n{horizon.upper()} | {feature_group}")
            print("Selected window:", window)
            print("Features:", len(features))
            print("Training:", train["date"].min(), "to", train["date"].max())
            print("Testing:", test["date"].min(), "to", test["date"].max())
            print("Model:", model_metrics)
            print("Baseline:", baseline_metrics)

            holdout_results.append({
                "horizon": horizon,
                "feature_group": feature_group,
                "window": window,
                "feature_count": len(features),
                **{f"model_{k}": v for k, v in model_metrics.items()},
                **{f"baseline_{k}": v for k, v in baseline_metrics.items()},
            })

            MODEL_DIR.mkdir(parents=True, exist_ok=True)

            joblib.dump(
                {
                    "pipeline": model,
                    "features": features,
                    "horizon": horizon,
                    "feature_group": feature_group,
                    "training_window": window,
                    "trained_until": str(train["date"].max().date()),
                    "model_type": "random_forest",
                },
                MODEL_DIR / f"{horizon}_{feature_group}_experiment.joblib",
            )

    pd.DataFrame(holdout_results).to_csv(HOLDOUT_FILE, index=False)

    print("\nResults saved:", RESULT_FILE)
    print("Holdout results saved:", HOLDOUT_FILE)
    print("Experimental models saved in:", MODEL_DIR)


if __name__ == "__main__":
    main()
