from pathlib import Path
import json
import joblib
import pandas as pd
import inspect

from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.model_selection import TimeSeriesSplit, RandomizedSearchCV
from sklearn.ensemble import AdaBoostClassifier
from sklearn.tree import DecisionTreeClassifier

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_FILE = BASE_DIR / "data" / "historical_gold_features.csv"
MODEL_DIR = BASE_DIR / "models"
RESULT_FILE = BASE_DIR / "data" / "adaboost_tuning_results.csv"

RANDOM_STATE = 42
N_ITER = 20
N_SPLITS = 4

TARGETS = {
    "next_day": {"target": "next_day_up", "gap": 1},
    "next_week": {"target": "next_week_up", "gap": 5},
}


def get_estimator_parameter():
    parameters = inspect.signature(AdaBoostClassifier).parameters
    return "estimator" if "estimator" in parameters else "base_estimator"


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

    cv = TimeSeriesSplit(n_splits=N_SPLITS, gap=gap)

    estimator_parameter = get_estimator_parameter()

    parameter_space = {
        "model__n_estimators": [50, 100, 200, 300],
        "model__learning_rate": [0.005, 0.01, 0.03, 0.05, 0.1, 0.3],
        f"model__{estimator_parameter}__max_depth": [1, 2],
        f"model__{estimator_parameter}__min_samples_split": [5, 10, 20],
        f"model__{estimator_parameter}__min_samples_leaf": [5, 10, 20, 30],
    }

    base_tree = DecisionTreeClassifier(random_state=RANDOM_STATE)

    ada = AdaBoostClassifier(
        **{estimator_parameter: base_tree},
        random_state=RANDOM_STATE,
    )

    pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("model", ada),
    ])

    scoring = {
        "roc_auc": "roc_auc",
        "balanced_accuracy": "balanced_accuracy",
    }

    print("\n" + "=" * 65)
    print(f"ADABOOST TUNING: {horizon.upper()}")
    print("=" * 65)
    print("Development rows:", len(development))
    print("Training rows:", len(training_data))
    print("Final test rows reserved:", len(data) - split)
    print("Validation folds:", N_SPLITS)
    print("Gap:", gap)

    search = RandomizedSearchCV(
        estimator=pipeline,
        param_distributions=parameter_space,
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

    cv_roc_auc = search.cv_results_["mean_test_roc_auc"][best_index]
    cv_roc_auc_std = search.cv_results_["std_test_roc_auc"][best_index]
    cv_ba = search.cv_results_["mean_test_balanced_accuracy"][best_index]
    cv_ba_std = search.cv_results_["std_test_balanced_accuracy"][best_index]
    train_roc_auc = search.cv_results_["mean_train_roc_auc"][best_index]

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    model_path = MODEL_DIR / f"{horizon}_classification_adaboost_tuned.joblib"
    joblib.dump(best_model, model_path)

    print("\nBest CV ROC-AUC:", round(cv_roc_auc, 4))
    print("CV ROC-AUC std:", round(cv_roc_auc_std, 4))
    print("Best CV balanced accuracy:", round(cv_ba, 4))
    print("CV balanced accuracy std:", round(cv_ba_std, 4))
    print("Training ROC-AUC:", round(train_roc_auc, 4))
    print("Best parameters:", search.best_params_)
    print("Saved:", model_path)

    return {
        "horizon": horizon,
        "model": "adaboost",
        "cv_roc_auc": cv_roc_auc,
        "cv_roc_auc_std": cv_roc_auc_std,
        "cv_balanced_accuracy": cv_ba,
        "cv_balanced_accuracy_std": cv_ba_std,
        "train_roc_auc": train_roc_auc,
        "best_parameters": json.dumps(search.best_params_),
        "train_rows": len(training_data),
        "validation_folds": N_SPLITS,
        "gap": gap,
    }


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

    features = [column for column in df.columns if column not in excluded]

    results = []

    for horizon, config in TARGETS.items():
        results.append(
            tune_horizon(df, features, horizon, config)
        )

    result_df = pd.DataFrame(results)
    RESULT_FILE.parent.mkdir(parents=True, exist_ok=True)
    result_df.to_csv(RESULT_FILE, index=False)

    print("\n" + "=" * 65)
    print("FINAL ADABOOST TUNING RESULTS")
    print("=" * 65)
    print(result_df.to_string(index=False))
    print("\nResults saved:", RESULT_FILE)


if __name__ == "__main__":
    main()
