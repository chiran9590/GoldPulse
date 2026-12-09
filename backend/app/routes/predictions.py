
from fastapi import APIRouter
from app.services.prediction_service import get_latest_predictions

router = APIRouter(
    prefix="/api/predictions",
    tags=["AI Predictions"],
)


@router.get("/latest")
def latest_predictions():
    return get_latest_predictions()
