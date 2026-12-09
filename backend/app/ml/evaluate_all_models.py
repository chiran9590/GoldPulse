from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch
import torch.nn as nn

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
OUTPUT_PATH = Path("data/all_models_test_results.csv")

TARGETS = {
    "next_day": {"target": "next_day_up", "gap": 1},
    "next_week": {"target": "next_week_up", "gap": 5},
}

TREE_MODELS = [
    "random_forest",
    "xgboost",
    "adaboost",
]

DEVICE = torch.device(
    "mps" if torch.backends.mps.is_available() else "cpu"
)


class GoldLSTM(nn.Module):
    def __init__(
        self,
        input_size,
        hidden_size,
        num_layers,
        dropout,
    ):
        super().__init__()

        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0,
        )

        self.output = nn.Linear(hidden_size, 1)

    def forward(self, x):
        sequence_output, _ = self.lstm(x)
        return self.output(sequence_output[:, -1, :]).squeeze(1)


def calculate_metrics(y_true, predictions, probabilities):
    return {
        "accuracy": accuracy_score(y_true, predictions),
        "balanced_accuracy": balanced_accuracy_score(
            y_true, predictions
        ),
        "roc_auc": (
            roc_auc_score(y_true, probabilities)
            if len(np.unique(y_true)) == 2
            else None
        ),
        "precision": precision_score(
            y_true, predictions, zero_division=0
        ),
        "recall": recall_score(
            y_true, predictions, zero_division=0
        ),
        "f1": f1_score(
            y_true, predictions, zero_division=0
        ),
        "confusion_matrix": confusion_matrix(
            y_true, predictions
        ).tolist(),
    }


def evaluate_tree_model(model, X_test, y_test):
    predictions = model.predict(X_test)

    probabilities = model.predict_proba(X_test)[:, 1]

    return calculate_metrics(
        y_test,
        predictions,
        probabilities,
    )


def evaluate_lstm(data, features, test_data, checkpoint_path):
    checkpoint = torch.load(
        checkpoint_path,
        map_location="cpu",
        weights_only=False,
    )

    params = checkpoint["params"]
    sequence_length = params["sequence_length"]

    raw = (
        data[features]
        .replace([np.inf, -np.inf], np.nan)
        .to_numpy(dtype=np.float32)
    )

    medians = checkpoint["medians"]
    means = checkpoint["means"]
    scales = checkpoint["scales"]

    imputed = np.where(np.isnan(raw), medians, raw)
    scaled = (imputed - means) / scales
    scaled = np.clip(scaled, -10, 10).astype(np.float32)

    test_start = len(data) - len(test_data)

    endpoints = np.arange(test_start, len(data))

    X_test = np.stack([
        scaled[end - sequence_length + 1:end + 1]
        for end in endpoints
    ]).astype(np.float32)

    model = GoldLSTM(
        input_size=len(features),
        hidden_size=params["hidden_size"],
        num_layers=params["num_layers"],
        dropout=params["dropout"],
    ).to(DEVICE)

    model.load_state_dict(checkpoint["state_dict"])
    model.eval()

    with torch.no_grad():
        X_tensor = torch.tensor(
            X_test,
            dtype=torch.float32,
            device=DEVICE,
        )

        probabilities = torch.sigmoid(
            model(X_tensor)
        ).cpu().numpy()

    predictions = (probabilities >= 0.5).astype(int)

    y_test = test_data[checkpoint["target"]].astype(int).to_numpy()

    return calculate_metrics(
        y_test,
        predictions,
        probabilities,
    )


def main():
    print("Loading engineered dataset...")
    print("LSTM evaluation device:", DEVICE)

    df = pd.read_csv(
        DATA_PATH,
        parse_dates=["date"],
    )

    df = df.sort_values("date").reset_index(drop=True)

    excluded = {
        "date",
        "next_day_return_pct",
        "next_week_return_pct",
        "next_day_up",
        "next_week_up",
    }

    features = [
        column for column in df.columns
        if column not in excluded
    ]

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
        y_test = test_data[target].astype(int).to_numpy()

        print("\n" + "=" * 70)
        print(f"FINAL TEST: {horizon.upper()}")
        print("=" * 70)

        print("Training rows:", len(training_data))
        print("Testing rows:", len(test_data))
        print(
            "Training dates:",
            training_data["date"].min().date(),
            "to",
            training_data["date"].max().date(),
        )
        print(
            "Testing dates:",
            test_data["date"].min().date(),
            "to",
            test_data["date"].max().date(),
        )

        baseline = DummyClassifier(
            strategy="most_frequent"
        )
        baseline.fit(X_train, y_train)

        baseline_metrics = evaluate_tree_model(
            baseline,
            X_test,
            y_test,
        )

        results.append({
            "horizon": horizon,
            "model": "majority_baseline",
            **baseline_metrics,
        })

        print("\nMAJORITY BASELINE")
        print(baseline_metrics)

        for model_name in TREE_MODELS:
            model_path = (
                MODEL_DIR /
                f"{horizon}_classification_{model_name}_tuned.joblib"
            )

            model = joblib.load(model_path)

            metrics = evaluate_tree_model(
                model,
                X_test,
                y_test,
            )

            results.append({
                "horizon": horizon,
                "model": model_name,
                **metrics,
            })

            print(f"\n{model_name.upper()}")
            print(metrics)

        lstm_path = MODEL_DIR / f"{horizon}_lstm_tuned.pt"

        lstm_metrics = evaluate_lstm(
            data,
            features,
            test_data,
            lstm_path,
        )

        results.append({
            "horizon": horizon,
            "model": "lstm",
            **lstm_metrics,
        })

        print("\nLSTM")
        print(lstm_metrics)

    results_df = pd.DataFrame(results)

    results_df.to_csv(
        OUTPUT_PATH,
        index=False,
    )

    print("\n" + "=" * 70)
    print("FINAL MODEL COMPARISON")
    print("=" * 70)

    columns = [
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
        results_df[columns]
        .round(4)
        .to_string(index=False)
    )

    print("\nResults saved:", OUTPUT_PATH)


if __name__ == "__main__":
    main()
