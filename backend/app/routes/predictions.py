import threading

from fastapi import APIRouter, BackgroundTasks

from app.services.prediction_service import get_latest_predictions
from app.services.supabase_service import get_daily_state
from app.ml.refresh_pipeline import main as run_refresh_pipeline

router = APIRouter(
    prefix="/api/predictions",
    tags=["AI Predictions"],
)

refresh_lock = threading.Lock()
refresh_running = False


def execute_refresh():
    global refresh_running

    try:
        run_refresh_pipeline()
    finally:
        with refresh_lock:
            refresh_running = False


@router.get("/latest")
def latest_predictions():
    return get_latest_predictions()


@router.post("/refresh")
def start_refresh(background_tasks: BackgroundTasks):
    global refresh_running

    with refresh_lock:
        if refresh_running:
            return {
                "status": "running",
                "message": "A data refresh is already running",
            }

        refresh_running = True

    try:
        background_tasks.add_task(execute_refresh)
    except Exception:
        with refresh_lock:
            refresh_running = False
        raise

    return {
        "status": "running",
        "message": "Data refresh started",
    }


@router.get("/refresh-status")
def refresh_status():
    with refresh_lock:
        if refresh_running:
            return {
                "status": "running",
                "message": "Downloading data and generating predictions",
            }

    try:
        state = get_daily_state()

        if state and state.get("refresh_status"):
            return state["refresh_status"]

        return {
            "status": "idle",
            "message": "No refresh has been performed yet",
        }

    except Exception as exc:
        return {
            "status": "unknown",
            "message": f"Unable to retrieve refresh status: {str(exc)}",
        }
