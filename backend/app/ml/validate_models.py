import numpy as np
import pandas as pd

from pathlib import Path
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

TARGETS = {
    "next_day": ("next_day_return_pct", "next_day_up", 1),
    "next_week": ("next_week_return_pct", "next_week_up", 5),
}


def models(task):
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


def main():
    df = pd.read_csv(DATA_FILE, parse_dates=["date"])
    targets = [
        "next_day_return_pct",
        "next_week_return_pct",
        "next_day_up",
        "next_week_up",
    ]
    features = [
        c for c in df.columns
        if c not in targets + ["date"]
    ]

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

            x_train = data.iloc[train_idx][features]
            y_train = data.iloc[train_idx][target]
            x_val = data.iloc[val_idx][features]
            y_val = data.iloc[val_idx][target]

            print(f"\n{horizon.upper()} | {task.upper()}")
            print("Validation dates:",
                  data.iloc[val_idx]["date"].min(),
                  "to",
                  data.iloc[val_idx]["date"].max())

            for name, estimator in models(task).items():
                pipeline = Pipeline([
                    ("imputer", SimpleImputer(strategy="median")),
                    ("model", estimator),
                ])

                pipeline.fit(x_train, y_train)

                if task == "regression":
                    pred = pipeline.predict(x_val)
                    metrics = {
                        "mae": mean_absolute_error(y_val, pred),
                        "rmse": np.sqrt(mean_squared_error(y_val, pred)),
                        "directional_accuracy": accuracy_score(
                            y_val > 0, pred > 0
                        ),
                    }
                else:
                    pred = pipeline.predict(x_val)
                    probabilities = pipeline.predict_proba(x_val)[:, 1]
                    metrics = {
                        "accuracy": accuracy_score(y_val, pred),
                        "balanced_accuracy": balanced_accuracy_score(
                            y_val, pred
                        ),
                        "roc_auc": (
                            roc_auc_score(y_val, probabilities)
                            if y_val.nunique() == 2 else np.nan
                        ),
                    }

                results.append({
                    "horizon": horizon,
                    "task": task,
                    "model": name,
                    **metrics,
                })

                print(f"\n{name}:")
                for metric, value in metrics.items():
                    print(f"{metric}: {value:.4f}")

    print("\nVALIDATION COMPARISON")
    print(pd.DataFrame(results).to_string(index=False))


if __name__ == "__main__":
    main()
