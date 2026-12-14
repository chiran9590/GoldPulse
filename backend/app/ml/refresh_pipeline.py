
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from app.ml.data_collection import main as collect_data
from app.ml.feature_engineering import main as build_features
from app.ml.news_collection import main as collect_news
from app.services.prediction_service import generate_predictions_from_local_data
from app.services.supabase_service import save_daily_state

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"

MACRO_FILE = DATA_DIR / "historical_gold_macro.csv"
FEATURE_FILE = DATA_DIR / "historical_gold_features.csv"
STATUS_FILE = DATA_DIR / "refresh_status.json"


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def read_previous_status():
    if not STATUS_FILE.exists():
        return {}

    try:
        with open(STATUS_FILE, "r") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return {}


def save_status(status):
    temporary_file = STATUS_FILE.with_suffix(".tmp")

    with open(temporary_file, "w") as file:
        json.dump(status, file, indent=2)

    temporary_file.replace(STATUS_FILE)


def validate_datasets():
    if not MACRO_FILE.exists():
        raise RuntimeError("Historical macro dataset was not created")

    if not FEATURE_FILE.exists():
        raise RuntimeError("Historical feature dataset was not created")

    macro = pd.read_csv(MACRO_FILE, parse_dates=["date"])
    features = pd.read_csv(FEATURE_FILE, parse_dates=["date"])

    if macro.empty or features.empty:
        raise RuntimeError("One or more datasets are empty")

    macro_date = macro["date"].max()
    feature_date = features["date"].max()

    if macro_date != feature_date:
        raise RuntimeError(
            f"Dataset dates do not match: "
            f"macro={macro_date}, features={feature_date}"
        )

    latest = macro.sort_values("date").iloc[-1]

    for column in ["gold_close", "dxy_close"]:
        if column not in macro.columns or pd.isna(latest[column]):
            raise RuntimeError(
                f"Latest market data is missing: {column}"
            )

    result = {
        "prediction_as_of": macro_date.strftime("%Y-%m-%d"),
        "gold_close": float(latest["gold_close"]),
        "dxy_close": float(latest["dxy_close"]),
        "macro_rows": len(macro),
        "feature_rows": len(features),
    }

    print("\nDATA VALIDATION PASSED")
    print("Latest market date:", result["prediction_as_of"])
    print("Gold futures:", result["gold_close"])
    print("DXY:", result["dxy_close"])
    print("Macro rows:", result["macro_rows"])
    print("Feature rows:", result["feature_rows"])

    return result


def main():
    previous_status = read_previous_status()
    attempt_time = utc_now()

    status = {
        "status": "running",
        "last_attempt_at": attempt_time,
        "last_successful_at": previous_status.get(
            "last_successful_at"
        ),
        "message": "Data refresh is running",
    }

    save_status(status)

    try:
        print("=" * 60)
        print("GOLDPULSE DATA REFRESH")
        print("=" * 60)

        print("\nSTEP 1: Collecting historical market and economic data")
        collect_data()

        print("\nSTEP 2: Rebuilding engineered features")
        build_features()

        print("\nSTEP 3: Validating datasets")
        market_data = validate_datasets()

        print("\nSTEP 4: Collecting news articles")
        news_result = None
        news_error = None

        try:
            news_result = collect_news()
        except Exception as exc:
            news_error = str(exc)
            print("NEWS COLLECTION WARNING:", news_error)

        print("\nSTEP 5: Generating predictions")
        predictions = generate_predictions_from_local_data()

        completed_time = utc_now()

        status.update({
            "status": "success",
            "last_attempt_at": attempt_time,
            "last_successful_at": completed_time,
            "prediction_as_of": market_data["prediction_as_of"],
            "generated_at": predictions["generated_at"],
            "gold_close": market_data["gold_close"],
            "dxy_close": market_data["dxy_close"],
            "macro_rows": market_data["macro_rows"],
            "feature_rows": market_data["feature_rows"],
            "news_status": "success" if news_result else "failed",
            "news_count": news_result["count"] if news_result else 0,
            "news_fetched_at": news_result["fetched_at"] if news_result else None,
            "news_sources": news_result["sources"] if news_result else [],
            "news_error": news_error,
            "message": "Refresh completed successfully" if news_result else "Market refresh succeeded; news collection failed",
        })

        save_daily_state(
            prediction_as_of=predictions["prediction_as_of"],
            predictions=predictions,
            refresh_status=status,
            news=news_result,
        )

        save_status(status)

        print("\nREFRESH COMPLETED SUCCESSFULLY")
        print(json.dumps(predictions, indent=2, default=str))

    except Exception as exc:
        status.update({
            "status": "failed",
            "last_attempt_at": attempt_time,
            "last_successful_at": previous_status.get(
                "last_successful_at"
            ),
            "failed_at": utc_now(),
            "message": str(exc),
        })

        save_status(status)
        print("\nREFRESH FAILED:", str(exc))
        raise


if __name__ == "__main__":
    main()
