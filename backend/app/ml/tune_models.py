from pathlib import Path
import json
import joblib
import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.model_selection import TimeSeriesSplit, RandomizedSearchCV
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_FILE = BASE_DIR / "data" / "historical_gold_features.csv"
MODEL_DIR = BASE_DIR / "models"
RESULT_FILE = BASE_DIR / "data" / "tuning_results.csv"

RANDOM_STATE = 42
N_ITER = 20
N_SPLITS = 4

TARGETS = {
    "next_day": {
        "target": "next_day_up",
        "gap": 1,
    },
    "next_week": {
        "target": "next_week_up",
        "gap": 5,
    },
}

RANDOM_FOREST_PARAMS = {
    "model__n_estimators": [300, 500, 700],
    "model__max_depth": [4, 6, 8, 10, 12],
    "model__min_samples_split": [10, 20, 30, 40],
    "model__min_samples_leaf": [5, 10, 15, 20, 30],
    "model__max_features": ["sqrt", 0.3, 0.5],
    "model__class_weight": ["balanced", "balanced_subsample"],
    "model__criterion": ["gini", "entropy"],
}

XGBOOST_PARAMS = {
    "model__n_estimators": [200, 300, 500, 700],
    "model__max_depth": [2, 3, 4],
    "model__learning_rate": [0.005, 0.01, 0.02, 0.03],
    "model__subsample": [0.6, 0.7, 0.8],
    "model__colsample_bytree": [0.5, 0.6, 0.7, 0.8],
    "model__min_child_weight": [5, 10, 15, 20],
    "model__reg_lambda": [5, 10, 20, 30],
    "model__reg_alpha": [0.01, 0.1, 0.5, 1],
    "model__gamma": [0.1, 0.3, 0.5, 1],
}


def get_estimators():
    return {
        "random_forest": (
            RandomForestClassifier(
                random_state=RANDOM_STATE,
                n_jobs=1,
            ),
            RANDOM_FOREST_PARAMS,
        ),
        "xgboost": (
            XGBClassifier(
                objective="binary:logistic",
                eval_metric="logloss",
                random_state=RANDOM_STATE,
                n_jobs=1,
                verbosity=0,
                tree_method="hist",
            ),
            XGBOOST_PARAMS,
        ),
    }


def tune_horizon(df, features, horizon, config):
    target = config["target"]
    gap = config["gap"]

    data = (
        df.dropna(subset=[target])
        .sort_values("date")
        .reset_index(drop=True)
    )

    split = int(len(data) * 0.80)

    development = data.iloc[:split].copy()
    training_data = development.iloc[:-gap].copy()

    x_train = training_data[features]
    y_train = training_data[target].astype(int)

    cv = TimeSeriesSplit(
        n_splits=N_SPLITS,
        gap=gap,
    )

    print("\n" + "=" * 65)
    print(f"TUNING: {horizon.upper()}")
    print("=" * 65)
    print("Development rows:", len(development))
    print("Training rows:", len(training_data))
    print("Development dates:",
          development["date"].min(), "to", development["date"].max())
    print("Final test rows reserved:", len(data) - split)
    print("Validation folds:", N_SPLITS)
    print("Gap:", gap)

    results = []

    scoring = {
        "roc_auc": "roc_auc",
        "balanced_accuracy": "balanced_accuracy",
    }

    for model_name, (estimator, params) in get_estimators().items():
        print(f"\nTuning {model_name.upper()}...", flush=True)

        pipeline = Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("model", estimator),
        ])

        search = RandomizedSearchCV(
            estimator=pipeline,
            param_distributions=params,
            n_iter=N_ITER,
            scoring=scoring,
            refit="roc_auc",
            cv=cv,
            random_state=RANDOM_STATE,
            n_jobs=1,
            pre_dispatch=1,
            verbose=1,
            error_score="raise",
            return_train_score=True,
        )

        search.fit(x_train, y_train)

        best_index = search.best_index_
        best_model = search.best_estimator_

        cv_roc_auc = search.cv_results_[
            "mean_test_roc_auc"
        ][best_index]

        cv_roc_auc_std = search.cv_results_[
            "std_test_roc_auc"
        ][best_index]

        cv_balanced_accuracy = search.cv_results_[
            "mean_test_balanced_accuracy"
        ][best_index]

        cv_balanced_accuracy_std = search.cv_results_[
            "std_test_balanced_accuracy"
        ][best_index]

        train_roc_auc = search.cv_results_[
            "mean_train_roc_auc"
        ][best_index]

        MODEL_DIR.mkdir(parents=True, exist_ok=True)

        model_path = MODEL_DIR / (
            f"{horizon}_classification_{model_name}_tuned.joblib"
        )

        joblib.dump(best_model, model_path)

        print("\nBest CV ROC-AUC:", round(cv_roc_auc, 4))
        print("CV ROC-AUC std:", round(cv_roc_auc_std, 4))
        print(
            "Best CV balanced accuracy:",
            round(cv_balanced_accuracy, 4),
        )
        print(
            "CV balanced accuracy std:",
            round(cv_balanced_accuracy_std, 4),
        )
        print("Training ROC-AUC:", round(train_roc_auc, 4))
        print("Best parameters:", search.best_params_)
        print("Saved:", model_path)

        results.append({
            "horizon": horizon,
            "model": model_name,
            "cv_roc_auc": cv_roc_auc,
            "cv_roc_auc_std": cv_roc_auc_std,
            "cv_balanced_accuracy": cv_balanced_accuracy,
            "cv_balanced_accuracy_std": cv_balanced_accuracy_std,
            "train_roc_auc": train_roc_auc,
            "best_parameters": json.dumps(search.best_params_),
            "train_rows": len(training_data),
            "validation_folds": N_SPLITS,
            "gap": gap,
        })

    return results


def main():
    print("Loading engineered dataset...", flush=True)

    df = pd.read_csv(DATA_FILE, parse_dates=["date"])
    df = df.sort_values("date").reset_index(drop=True)

    excluded = [
        "date",
        "next_day_return_pct",
        "next_week_return_pct",
        "next_day_up",
        "next_week_up",
    ]

    features = [
        column for column in df.columns
        if column not in excluded
    ]

    print("Dataset:", df.shape)
    print("Features:", len(features))

    all_results = []

    for horizon, config in TARGETS.items():
        all_results.extend(
            tune_horizon(df, features, horizon, config)
        )

    results = pd.DataFrame(all_results)

    RESULT_FILE.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(RESULT_FILE, index=False)

    print("\n" + "=" * 65)
    print("FINAL RANDOM FOREST / XGBOOST TUNING RESULTS")
    print("=" * 65)
    print(results.to_string(index=False))
    print("\nResults saved:", RESULT_FILE)


if __name__ == "__main__":
    main()
