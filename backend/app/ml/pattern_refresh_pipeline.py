
import json
from datetime import datetime, timezone
from pathlib import Path

from app.ml.data_collection import main as collect_data
from app.ml.hourly_pattern_features import main as build_features
from app.ml.hourly_outcome_builder import main as build_outcomes
from app.ml.hourly_pattern_engine import main as generate_matches
from app.services.pattern_service import get_latest_pattern_analysis

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
STATUS_FILE = DATA_DIR / "pattern_refresh_status.json"


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def read_status():
    if not STATUS_FILE.exists():
        return {}

    try:
        with open(STATUS_FILE, "r") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return {}


def save_status(status):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temporary_file = STATUS_FILE.with_suffix(".tmp")

    with open(temporary_file, "w") as file:
        json.dump(status, file, indent=2)

    temporary_file.replace(STATUS_FILE)


def main():
    previous = read_status()
    attempt_time = utc_now()

    status = {
        "status": "running",
        "stage": "Starting hourly refresh",
        "last_attempt_at": attempt_time,
        "last_successful_at": previous.get("last_successful_at"),
        "message": "Hourly historical pattern refresh started",
    }

    save_status(status)

    try:
        steps = [
            ("Collecting market and economic data", collect_data),
            ("Building hourly pattern features", build_features),
            ("Building session outcomes", build_outcomes),
            ("Generating hourly historical matches", generate_matches),
        ]

        for stage, function in steps:
            print(f"\n{stage}", flush=True)
            status["stage"] = stage
            save_status(status)
            function()

        print("\nValidating hourly pattern analysis", flush=True)
        result = get_latest_pattern_analysis()

        if result.get("status") != "success":
            raise RuntimeError("Hourly pattern analysis validation failed")

        completed_time = utc_now()

        status.update({
            "status": "success",
            "stage": "Completed",
            "last_successful_at": completed_time,
            "analysis_as_of": result["analysis_as_of"],
            "generated_at": result["generated_at"],
            "message": "Hourly historical pattern refresh completed successfully",
        })

        save_status(status)
        print("\nHOURLY PATTERN REFRESH COMPLETED", flush=True)
        return result

    except Exception as exc:
        status.update({
            "status": "failed",
            "stage": "Failed",
            "failed_at": utc_now(),
            "message": str(exc),
        })

        save_status(status)
        print("\nHOURLY PATTERN REFRESH FAILED:", str(exc), flush=True)
        raise


if __name__ == "__main__":
    main()
