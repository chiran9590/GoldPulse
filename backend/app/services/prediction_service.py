from functools import lru_cache
from pathlib import Path
from datetime import datetime, timezone

import joblib
import pandas as pd
from fastapi import HTTPException

from app.services.supabase_service import get_daily_state

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "models"

FEATURE_FILE = DATA_DIR / "historical_gold_features.csv"
MACRO_FILE = DATA_DIR / "historical_gold_macro.csv"

MODEL_FILES = {
    "next_day": (
        "next_day_classification_xgboost_tuned.joblib",
        "XGBoost",
        "Next trading session",
    ),
    "next_week": (
        "next_week_classification_adaboost_tuned.joblib",
        "AdaBoost",
        "Next 5 trading sessions",
    ),
}


@lru_cache(maxsize=2)
def load_model(filename):
    path = MODEL_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"Model file not found: {filename}")

    return joblib.load(path)


def predict_horizon(features, horizon):
    filename, model_name, description = MODEL_FILES[horizon]
    model = load_model(filename)
    expected_features = list(model.feature_names_in_)
    missing_columns = [
        column for column in expected_features
        if column not in features.columns
    ]
    if missing_columns:
        raise ValueError(f"Missing model features: {missing_columns}")
    input_data = features[expected_features]
    missing_values = [
        column for column in expected_features
        if pd.isna(input_data.iloc[0][column])
    ]
    probabilities = model.predict_proba(input_data)[0]
    classes = list(model.classes_)
    up_probability = float(probabilities[classes.index(1)])
    down_probability = float(probabilities[classes.index(0)])
    estimator = model.named_steps["model"]
    importances = sorted(
        zip(expected_features, estimator.feature_importances_),
        key=lambda item: item[1],
        reverse=True,
    )
    top_features = [
        {
            "feature": feature,
            "importance": round(float(importance), 4),
        }
        for feature, importance in importances[:5]
    ]
    return {
        "horizon": horizon,
        "description": description,
        "model": model_name,
        "direction": "UP" if up_probability >= 0.5 else "DOWN",
        "probability_up": round(up_probability, 4),
        "probability_down": round(down_probability, 4),
        "imputed_features": missing_values,
        "top_features": top_features,
    }


def generate_predictions_from_local_data():
    if not FEATURE_FILE.exists() or not MACRO_FILE.exists():
        raise RuntimeError("Prediction datasets are unavailable")

    features = pd.read_csv(FEATURE_FILE, parse_dates=["date"])
    macro = pd.read_csv(MACRO_FILE, parse_dates=["date"])

    if features.empty or macro.empty:
        raise ValueError("Prediction datasets are empty")

    latest_features = features.sort_values("date").iloc[[-1]]
    latest_macro = macro.sort_values("date").iloc[-1]

    prediction_date = latest_features.iloc[0]["date"]

    if latest_macro["date"] != prediction_date:
        raise ValueError(
            "Feature and macro datasets have different latest dates"
        )

    feature_columns = latest_features.drop(
        columns=[
            "date",
            "next_day_return_pct",
            "next_week_return_pct",
            "next_day_up",
            "next_week_up",
        ],
        errors="ignore",
    )

    predictions = {
        horizon: predict_horizon(feature_columns, horizon)
        for horizon in MODEL_FILES
    }

    return {
        "status": "success",
        "prediction_as_of": prediction_date.strftime("%Y-%m-%d"),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "market_data": {
            "instrument": "GC=F",
            "instrument_name": "COMEX Gold Futures",
            "gold_close": float(latest_macro["gold_close"]),
            "dxy_close": float(latest_macro["dxy_close"]),
            "source": "Yahoo Finance",
        },
        "predictions": predictions,
        "model_note": (
            "Probabilities are model outputs, not calibrated "
            "confidence estimates or guaranteed outcomes."
        ),
    }


def get_latest_predictions():
    try:
        state = get_daily_state()

        if not state:
            raise HTTPException(
                status_code=503,
                detail="No predictions are available yet. Run the daily refresh first.",
            )

        predictions = state.get("predictions")

        if not predictions or not predictions.get("predictions"):
            raise HTTPException(
                status_code=503,
                detail="Saved prediction data is incomplete.",
            )

        return predictions

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Could not retrieve predictions from Supabase: {str(exc)}",
        )
