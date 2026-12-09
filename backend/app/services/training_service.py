from pathlib import Path
import json

import pandas as pd
from fastapi import HTTPException

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"

TEST_FILE = DATA_DIR / "all_models_test_results.csv"
TUNING_FILES = [
    DATA_DIR / "tuning_results.csv",
    DATA_DIR / "adaboost_tuning_results.csv",
    DATA_DIR / "lstm_tuning_results.csv",
]
FEATURE_FILE = DATA_DIR / "historical_gold_features.csv"

TARGET_COLUMNS = [
    "next_day_return_pct",
    "next_week_return_pct",
    "next_day_up",
    "next_week_up",
]


def read_records(path):
    df = pd.read_csv(path)
    return json.loads(df.to_json(orient="records"))


def get_training_summary():
    required_files = [TEST_FILE, FEATURE_FILE, *TUNING_FILES]

    missing_files = [
        path.name for path in required_files if not path.exists()
    ]

    if missing_files:
        raise HTTPException(
            status_code=503,
            detail=f"Training result files missing: {missing_files}",
        )

    try:
        test_results = read_records(TEST_FILE)

        tuning_results = []
        for path in TUNING_FILES:
            tuning_results.extend(read_records(path))

        for row in tuning_results:
            parameters = row.get("best_parameters")
            if isinstance(parameters, str):
                try:
                    row["best_parameters"] = json.loads(parameters)
                except json.JSONDecodeError:
                    row["best_parameters"] = {}

        for row in test_results:
            matrix = row.get("confusion_matrix")
            if isinstance(matrix, str):
                try:
                    row["confusion_matrix"] = json.loads(matrix)
                except json.JSONDecodeError:
                    pass

        features = pd.read_csv(
            FEATURE_FILE,
            usecols=["date"],
            parse_dates=["date"],
        )

        full_features = pd.read_csv(FEATURE_FILE, nrows=1)
        feature_count = len([
            column for column in full_features.columns
            if column not in ["date", *TARGET_COLUMNS]
        ])

        return {
            "status": "success",
            "dataset": {
                "name": "Historical Gold and Macro Dataset",
                "file": FEATURE_FILE.name,
                "rows": len(features),
                "feature_count": feature_count,
                "start_date": features["date"].min().strftime("%Y-%m-%d"),
                "end_date": features["date"].max().strftime("%Y-%m-%d"),
                "target_horizons": [
                    "Next trading session",
                    "Next 5 trading sessions",
                ],
                "split_method": "Chronological 80% development / 20% test",
                "validation_method": "4-fold TimeSeriesSplit within development data",
            },
            "test_results": test_results,
            "validation_results": tuning_results,
            "evaluation_note": (
                "The final test period has already been inspected and used "
                "during model comparison and selection. Results should not "
                "be treated as an untouched independent assessment."
            ),
        }

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Unable to load training results: {str(exc)}",
        )
