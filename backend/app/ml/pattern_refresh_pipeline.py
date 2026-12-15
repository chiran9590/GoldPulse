import json
from datetime import datetime, timezone
from pathlib import Path

from app.ml.data_collection import main as collect_data
from app.ml.pattern_features import main as build_features
from app.ml.pattern_engine import main as generate_matches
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
        "stage": "Starting refresh",
        "last_attempt_at": attempt_time,
        "last_successful_at": previous.get("last_successful_at"),
        "message": "Historical pattern refresh started",
    }

    save_status(status)

    try:
        print("\nSTEP 1: Collecting historical market and economic data")
        status["stage"] = "Collecting market and economic data"
        save_status(status)
        collect_data()

        print("\nSTEP 2: Rebuilding historical pattern features")
        status["stage"] = "Building pattern features"
        save_status(status)
        build_features()

        print("\nSTEP 3: Generating historical pattern matches")
        status["stage"] = "Generating historical matches"
        save_status(status)
        generate_matches()

        print("\nSTEP 4: Validating generated analysis")
        result = get_latest_pattern_analysis()

        if result.get("status") != "success":
            raise RuntimeError("Historical pattern analysis validation failed")

        completed_time = utc_now()

        status.update({
            "status": "success",
            "stage": "Completed",
            "last_successful_at": completed_time,
            "analysis_as_of": result["analysis_as_of"],
            "generated_at": result["generated_at"],
            "message": "Historical pattern refresh completed successfully",
        })

        save_status(status)
        print("\nHISTORICAL PATTERN REFRESH COMPLETED")
        return result

    except Exception as exc:
        status.update({
            "status": "failed",
            "stage": "Failed",
            "failed_at": utc_now(),
            "message": str(exc),
        })

        save_status(status)
        print("\nHISTORICAL PATTERN REFRESH FAILED:", str(exc))
        raise


if __name__ == "__main__":
    main()
