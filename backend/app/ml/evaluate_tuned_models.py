from pathlib import Path
import joblib
import pandas as pd

from sklearn.dummy import DummyClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    roc_auc_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
)

DATA_PATH = Path("data/historical_gold_features.csv")
MODEL_DIR = Path("models")
OUTPUT_PATH = Path("data/tuned_test_results.csv")

TARGETS = {
    "next_day": {"target": "next_day_up", "gap": 1},
    "next_week": {"target": "next_week_up", "gap": 5},
}

MODEL_FILES = {
    "random_forest": "{horizon}_classification_random_forest_tuned.joblib",
    "xgboost": "{horizon}_classification_xgboost_tuned.joblib",
}


def evaluate_model(model, X_test, y_test):
    predictions = model.predict(X_test)

    probabilities = None
    if hasattr(model, "predict_proba"):
        probabilities = model.predict_proba(X_test)[:, 1]

    return {
        "accuracy": accuracy_score(y_test, predictions),
        "balanced_accuracy": balanced_accuracy_score(y_test, predictions),
        "roc_auc": (
            roc_auc_score(y_test, probabilities)
            if probabilities is not None and y_test.nunique() == 2
            else None
        ),
        "precision": precision_score(y_test, predictions, zero_division=0),
        "recall": recall_score(y_test, predictions, zero_division=0),
        "f1": f1_score(y_test, predictions, zero_division=0),
        "confusion_matrix": confusion_matrix(y_test, predictions).tolist(),
    }


def main():
    print("Loading engineered dataset...")
    df = pd.read_csv(DATA_PATH, parse_dates=["date"])
    df = df.sort_values("date").reset_index(drop=True)

    excluded = {
        "date",
        "next_day_return_pct",
        "next_week_return_pct",
        "next_day_up",
        "next_week_up",
    }
    features = [column for column in df.columns if column not in excluded]

    results = []

    for horizon, config in TARGETS.items():
        target = config["target"]
        gap = config["gap"]

        data = df.dropna(subset=[target]).copy()
        data = data.sort_values("date").reset_index(drop=True)

        split = int(len(data) * 0.80)

        training_data = data.iloc[:split - gap]
        test_data = data.iloc[split:]

        X_train = training_data[features]
        y_train = training_data[target].astype(int)

        X_test = test_data[features]
        y_test = test_data[target].astype(int)

        print("\n" + "=" * 65)
        print(f"FINAL TEST: {horizon.upper()}")
        print("=" * 65)
        print(f"Training rows: {len(training_data)}")
        print(f"Testing rows:  {len(test_data)}")
        print(f"Training dates: {training_data['date'].min().date()} to {training_data['date'].max().date()}")
        print(f"Testing dates:  {test_data['date'].min().date()} to {test_data['date'].max().date()}")

        baseline = DummyClassifier(strategy="most_frequent")
        baseline.fit(X_train, y_train)

        baseline_metrics = evaluate_model(baseline, X_test, y_test)
        results.append({
            "horizon": horizon,
            "model": "majority_baseline",
            **baseline_metrics,
        })

        print("\nMAJORITY BASELINE")
        print(baseline_metrics)

        for model_name, filename in MODEL_FILES.items():
            model_path = MODEL_DIR / filename.format(horizon=horizon)

            model = joblib.load(model_path)
            metrics = evaluate_model(model, X_test, y_test)

            results.append({
                "horizon": horizon,
                "model": model_name,
                **metrics,
            })

            print(f"\n{model_name.upper()}")
            print(metrics)

    results_df = pd.DataFrame(results)
    results_df.to_csv(OUTPUT_PATH, index=False)

    print("\n" + "=" * 65)
    print("FINAL TEST COMPARISON")
    print("=" * 65)

    display_columns = [
        "horizon",
        "model",
        "accuracy",
        "balanced_accuracy",
        "roc_auc",
        "precision",
        "recall",
        "f1",
    ]

    print(
        results_df[display_columns]
        .round(4)
        .to_string(index=False)
    )

    print(f"\nResults saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
