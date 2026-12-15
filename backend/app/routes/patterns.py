import threading

from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.services.pattern_service import get_latest_pattern_analysis
from app.ml.pattern_refresh_pipeline import main as run_pattern_refresh

router = APIRouter(
    prefix="/api/patterns",
    tags=["Historical Pattern Analysis"],
)

refresh_lock = threading.Lock()
refresh_running = False


def execute_pattern_refresh():
    global refresh_running

    try:
        run_pattern_refresh()
    finally:
        with refresh_lock:
            refresh_running = False


@router.get("/latest")
def latest_pattern_analysis():
    return get_latest_pattern_analysis()


@router.post("/refresh")
def start_pattern_refresh(background_tasks: BackgroundTasks):
    global refresh_running

    with refresh_lock:
        if refresh_running:
            return {
                "status": "running",
                "message": "A historical pattern refresh is already running",
            }

        refresh_running = True

    try:
        background_tasks.add_task(execute_pattern_refresh)
    except Exception:
        with refresh_lock:
            refresh_running = False
        raise

    return {
        "status": "running",
        "message": "Historical pattern refresh started",
    }


@router.get("/refresh-status")
def pattern_refresh_status():
    with refresh_lock:
        if refresh_running:
            status = "running"
        else:
            status = None

    from app.ml.pattern_refresh_pipeline import read_status

    saved_status = read_status()

    if status == "running":
        return saved_status

    return saved_status or {
        "status": "idle",
        "message": "No historical pattern refresh has been performed yet",
    }
