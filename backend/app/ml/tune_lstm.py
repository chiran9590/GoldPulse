from pathlib import Path
import itertools
import json
import random

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader

from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import roc_auc_score, balanced_accuracy_score

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = BASE_DIR / "data" / "historical_gold_features.csv"
MODEL_DIR = BASE_DIR / "models"
RESULT_PATH = BASE_DIR / "data" / "lstm_tuning_results.csv"

TARGETS = {
    "next_day": {"target": "next_day_up", "gap": 1},
    "next_week": {"target": "next_week_up", "gap": 5},
}

N_ITER = 8
N_SPLITS = 4
MAX_EPOCHS = 60
PATIENCE = 8
RANDOM_STATE = 42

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


def prepare_features(data, features, fit_end):
    raw = (
        data[features]
        .replace([np.inf, -np.inf], np.nan)
        .to_numpy(dtype=np.float32)
    )

    training_raw = raw[:fit_end + 1]

    medians = np.nanmedian(training_raw, axis=0)
    medians = np.where(np.isfinite(medians), medians, 0)

    imputed = np.where(np.isnan(raw), medians, raw)

    means = imputed[:fit_end + 1].mean(axis=0)
    scales = imputed[:fit_end + 1].std(axis=0)
    scales = np.where(scales < 1e-8, 1, scales)

    scaled = (imputed - means) / scales
    scaled = np.clip(scaled, -10, 10)

    return scaled.astype(np.float32), medians, means, scales


def make_sequences(X, endpoints, sequence_length):
    return np.stack([
        X[end - sequence_length + 1:end + 1]
        for end in endpoints
    ]).astype(np.float32)


def create_model(params, input_size):
    return GoldLSTM(
        input_size=input_size,
        hidden_size=params["hidden_size"],
        num_layers=params["num_layers"],
        dropout=params["dropout"],
    ).to(DEVICE)


def train_model(
    model,
    X_train,
    y_train,
    X_val,
    y_val,
    learning_rate,
    batch_size,
):
    torch.manual_seed(RANDOM_STATE)

    if DEVICE.type == "mps":
        torch.mps.manual_seed(RANDOM_STATE)

    X_train = torch.tensor(X_train, dtype=torch.float32)
    y_train = torch.tensor(y_train, dtype=torch.float32)

    X_val = torch.tensor(X_val, dtype=torch.float32, device=DEVICE)
    y_val = torch.tensor(y_val, dtype=torch.float32, device=DEVICE)

    dataset = TensorDataset(X_train, y_train)

    generator = torch.Generator()
    generator.manual_seed(RANDOM_STATE)

    loader = DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=True,
        generator=generator,
        drop_last=False,
    )

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=learning_rate,
        weight_decay=0.01,
    )

    criterion = nn.BCEWithLogitsLoss()

    best_loss = float("inf")
    best_state = None
    best_epoch = 0
    patience_count = 0

    for epoch in range(MAX_EPOCHS):
        model.train()

        for batch_x, batch_y in loader:
            batch_x = batch_x.to(DEVICE)
            batch_y = batch_y.to(DEVICE)

            optimizer.zero_grad()

            logits = model(batch_x)
            loss = criterion(logits, batch_y)

            loss.backward()
            torch.nn.utils.clip_grad_norm_(
                model.parameters(), 1.0
            )
            optimizer.step()

        model.eval()

        with torch.no_grad():
            val_logits = model(X_val)
            val_loss = criterion(val_logits, y_val).item()

        if val_loss < best_loss:
            best_loss = val_loss
            best_epoch = epoch + 1
            best_state = {
                key: value.detach().cpu().clone()
                for key, value in model.state_dict().items()
            }
            patience_count = 0
        else:
            patience_count += 1

        if patience_count >= PATIENCE:
            break

    if best_state is None:
        raise RuntimeError("LSTM training did not produce a valid model")

    model.load_state_dict(best_state)

    return model, best_epoch, best_loss


def evaluate_candidate(
    data,
    features,
    target,
    gap,
    params,
    split,
):
    sequence_length = params["sequence_length"]

    endpoints = np.arange(
        sequence_length - 1,
        split - gap,
    )

    cv = TimeSeriesSplit(
        n_splits=N_SPLITS,
        gap=gap,
    )

    auc_scores = []
    ba_scores = []
    epochs = []

    y = data[target].to_numpy(dtype=np.float32)

    for fold, (train_positions, val_positions) in enumerate(
        cv.split(endpoints), start=1
    ):
        train_endpoints = endpoints[train_positions]
        val_endpoints = endpoints[val_positions]

        cut = int(len(train_endpoints) * 0.85)

        fit_endpoints = train_endpoints[:cut - gap]
        early_endpoints = train_endpoints[cut:]

        if len(fit_endpoints) == 0 or len(early_endpoints) == 0:
            continue

        X_scaled, _, _, _ = prepare_features(
            data,
            features,
            int(fit_endpoints[-1]),
        )

        X_fit = make_sequences(
            X_scaled, fit_endpoints, sequence_length
        )
        X_early = make_sequences(
            X_scaled, early_endpoints, sequence_length
        )
        X_val = make_sequences(
            X_scaled, val_endpoints, sequence_length
        )

        model = create_model(params, len(features))

        model, best_epoch, _ = train_model(
            model,
            X_fit,
            y[fit_endpoints],
            X_early,
            y[early_endpoints],
            params["learning_rate"],
            params["batch_size"],
        )

        model.eval()

        with torch.no_grad():
            val_tensor = torch.tensor(
                X_val,
                dtype=torch.float32,
                device=DEVICE,
            )
            probabilities = torch.sigmoid(
                model(val_tensor)
            ).cpu().numpy()

        predictions = (probabilities >= 0.5).astype(int)

        auc = roc_auc_score(y[val_endpoints], probabilities)
        ba = balanced_accuracy_score(
            y[val_endpoints], predictions
        )

        auc_scores.append(auc)
        ba_scores.append(ba)
        epochs.append(best_epoch)

        print(
            f"      Fold {fold}: "
            f"ROC-AUC={auc:.4f}, "
            f"balanced accuracy={ba:.4f}, "
            f"best epoch={best_epoch}",
            flush=True,
        )

        del model

        if DEVICE.type == "mps":
            torch.mps.empty_cache()

    if len(auc_scores) != N_SPLITS:
        raise RuntimeError("Not all LSTM validation folds completed")

    return (
        float(np.mean(auc_scores)),
        float(np.std(auc_scores)),
        float(np.mean(ba_scores)),
        float(np.std(ba_scores)),
        int(np.median(epochs)),
    )


def main():
    print("Loading engineered dataset...", flush=True)
    print("Device:", DEVICE)

    df = pd.read_csv(DATA_PATH, parse_dates=["date"])
    df = df.sort_values("date").reset_index(drop=True)

    excluded = {
        "date",
        "next_day_return_pct",
        "next_week_return_pct",
        "next_day_up",
        "next_week_up",
    }

    features = [c for c in df.columns if c not in excluded]

    candidates = list(itertools.product(
        [20, 30, 60],
        [32, 64],
        [1, 2],
        [0.1, 0.2],
        [0.0005, 0.001],
        [32, 64],
    ))

    random.seed(RANDOM_STATE)
    selected = random.sample(
        candidates,
        min(N_ITER, len(candidates)),
    )

    parameter_sets = [
        {
            "sequence_length": item[0],
            "hidden_size": item[1],
            "num_layers": item[2],
            "dropout": item[3],
            "learning_rate": item[4],
            "batch_size": item[5],
        }
        for item in selected
    ]

    results = []
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    for horizon, config in TARGETS.items():
        target = config["target"]
        gap = config["gap"]

        data = (
            df.dropna(subset=[target])
            .reset_index(drop=True)
        )

        split = int(len(data) * 0.80)

        print("\n" + "=" * 65)
        print("FINAL LSTM TUNING:", horizon.upper())
        print("=" * 65)
        print("Dataset rows:", len(data))
        print("Development rows:", split)
        print("Final test rows reserved:", len(data) - split)
        print("Validation folds:", N_SPLITS)
        print("Gap:", gap)

        best_score = -1
        best_params = None
        best_epochs = None
        best_ba = None
        best_auc_std = None
        best_ba_std = None

        for number, params in enumerate(parameter_sets, start=1):
            print(f"\nCandidate {number}/{len(parameter_sets)}")
            print(params)

            (
                score,
                auc_std,
                ba,
                ba_std,
                epochs,
            ) = evaluate_candidate(
                data,
                features,
                target,
                gap,
                params,
                split,
            )

            print(
                f"Mean CV ROC-AUC: {score:.4f} "
                f"(std {auc_std:.4f})"
            )
            print(
                f"Mean CV balanced accuracy: {ba:.4f} "
                f"(std {ba_std:.4f})"
            )

            if score > best_score:
                best_score = score
                best_params = params.copy()
                best_epochs = epochs
                best_ba = ba
                best_auc_std = auc_std
                best_ba_std = ba_std

        print("\nBEST LSTM CONFIGURATION")
        print("CV ROC-AUC:", round(best_score, 4))
        print("CV ROC-AUC std:", round(best_auc_std, 4))
        print("CV balanced accuracy:", round(best_ba, 4))
        print("CV balanced accuracy std:", round(best_ba_std, 4))
        print("Parameters:", best_params)
        print("Median best epoch:", best_epochs)

        # Refit on development data only.
        # Keep a chronological early-stopping segment.
        sequence_length = best_params["sequence_length"]

        endpoints = np.arange(
            sequence_length - 1,
            split - gap,
        )

        cut = int(len(endpoints) * 0.85)

        fit_endpoints = endpoints[:cut - gap]
        early_endpoints = endpoints[cut:]

        X_scaled, medians, means, scales = prepare_features(
            data,
            features,
            int(fit_endpoints[-1]),
        )

        X_fit = make_sequences(
            X_scaled, fit_endpoints, sequence_length
        )
        X_early = make_sequences(
            X_scaled, early_endpoints, sequence_length
        )

        y = data[target].to_numpy(dtype=np.float32)

        model = create_model(best_params, len(features))

        model, final_epoch, final_loss = train_model(
            model,
            X_fit,
            y[fit_endpoints],
            X_early,
            y[early_endpoints],
            best_params["learning_rate"],
            best_params["batch_size"],
        )

        checkpoint = {
            "state_dict": model.state_dict(),
            "params": best_params,
            "features": features,
            "medians": medians,
            "means": means,
            "scales": scales,
            "final_epoch": final_epoch,
            "final_validation_loss": final_loss,
            "target": target,
            "gap": gap,
        }

        model_path = MODEL_DIR / f"{horizon}_lstm_tuned.pt"
        torch.save(checkpoint, model_path)

        print("Saved:", model_path)

        results.append({
            "horizon": horizon,
            "model": "lstm",
            "cv_roc_auc": best_score,
            "cv_roc_auc_std": best_auc_std,
            "cv_balanced_accuracy": best_ba,
            "cv_balanced_accuracy_std": best_ba_std,
            "best_parameters": json.dumps(best_params),
            "best_epochs": best_epochs,
            "final_epoch": final_epoch,
            "final_validation_loss": final_loss,
        })

        del model

        if DEVICE.type == "mps":
            torch.mps.empty_cache()

    results_df = pd.DataFrame(results)
    RESULT_PATH.parent.mkdir(parents=True, exist_ok=True)
    results_df.to_csv(RESULT_PATH, index=False)

    print("\n" + "=" * 65)
    print("FINAL LSTM TUNING RESULTS")
    print("=" * 65)
    print(results_df.to_string(index=False))
    print("\nResults saved:", RESULT_PATH)


if __name__ == "__main__":
    main()
