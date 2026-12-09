from pathlib import Path
import joblib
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
MODEL_DIR = BASE_DIR / "models"
RESULT_FILE = BASE_DIR / "data" / "model_results.csv"

TARGETS = {
    "next_day": {
        "regression": "next_day_return_pct",
        "classification": "next_day_up",
        "gap": 1,
    },
    "next_week": {
        "regression": "next_week_return_pct",
        "classification": "next_week_up",
        "gap": 5,
    },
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


def evaluate_regression(model, x_test, y_test):
    predictions = model.predict(x_test)

    return {
        "mae": mean_absolute_error(y_test, predictions),
        "rmse": np.sqrt(mean_squared_error(y_test, predictions)),
        "directional_accuracy": accuracy_score(
            np.asarray(y_test) > 0,
            predictions > 0,
        ),
    }


def evaluate_classification(model, x_test, y_test):
    predictions = model.predict(x_test)
    probabilities = model.predict_proba(x_test)[:, 1]

    result = {
        "accuracy": accuracy_score(y_test, predictions),
        "balanced_accuracy": balanced_accuracy_score(y_test, predictions),
        "roc_auc": np.nan,
    }

    if len(np.unique(y_test)) == 2:
        result["roc_auc"] = roc_auc_score(y_test, probabilities)

    return result


def train_horizon(df, features, horizon, config):
    print(f"\n{'=' * 55}")
    print(f"TRAINING: {horizon.upper()}")
    print(f"{'=' * 55}")

    results = []

    for task, target in [
        ("regression", config["regression"]),
        ("classification", config["classification"]),
    ]:
        data = df.dropna(subset=[target]).copy()
        data = data.sort_values("date").reset_index(drop=True)

        n = len(data)
        split = int(n * 0.80)
        gap = config["gap"]

        train_idx = np.arange(0, split - gap)
        test_idx = np.arange(split, n)

        x_train = data.iloc[train_idx][features]
        y_train = data.iloc[train_idx][target]

        x_test = data.iloc[test_idx][features]
        y_test = data.iloc[test_idx][target]

        print(f"\nTask: {task}")
        print("Training:", len(x_train))
        print("Testing:", len(x_test))
        print(
            "Training dates:",
            data.iloc[train_idx]["date"].min(),
            "to",
            data.iloc[train_idx]["date"].max(),
        )
        print(
            "Testing dates:",
            data.iloc[test_idx]["date"].min(),
            "to",
            data.iloc[test_idx]["date"].max(),
        )

        for model_name, estimator in get_models(task).items():
            pipeline = Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                ("model", estimator),
            ])

            pipeline.fit(x_train, y_train)

            if task == "regression":
                metrics = evaluate_regression(pipeline, x_test, y_test)
            else:
                metrics = evaluate_classification(pipeline, x_test, y_test)

            row = {
                "horizon": horizon,
                "task": task,
                "model": model_name,
                "train_rows": len(x_train),
                "test_rows": len(x_test),
                **metrics,
            }
            results.append(row)

            print(f"\n{model_name.upper()}:")
            for metric, value in metrics.items():
                print(f"{metric}: {value:.4f}")

            if model_name != "baseline":
                MODEL_DIR.mkdir(parents=True, exist_ok=True)
                model_path = MODEL_DIR / f"{horizon}_{task}_{model_name}.joblib"
                joblib.dump(pipeline, model_path)
                print("Saved:", model_path)

    return results


def main():
    print("Loading engineered dataset...")
    df = pd.read_csv(DATA_FILE, parse_dates=["date"])
    df = df.sort_values("date").reset_index(drop=True)

    target_columns = [
        "next_day_return_pct",
        "next_week_return_pct",
        "next_day_up",
        "next_week_up",
    ]

    features = [
        column for column in df.columns
        if column not in target_columns + ["date"]
    ]

    print("Dataset:", df.shape)
    print("Features:", len(features))

    all_results = []

    for horizon, config in TARGETS.items():
        all_results.extend(
            train_horizon(df, features, horizon, config)
        )

    results = pd.DataFrame(all_results)
    RESULT_FILE.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(RESULT_FILE, index=False)

    print("\n" + "=" * 55)
    print("MODEL COMPARISON")
    print("=" * 55)
    print(results.to_string(index=False))

    print("\nResults saved:", RESULT_FILE)


if __name__ == "__main__":
    main()
