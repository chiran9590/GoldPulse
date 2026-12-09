from fastapi import APIRouter
from app.services.training_service import get_training_summary

router = APIRouter(
    prefix="/api/training",
    tags=["Model Training"],
)

@router.get("/summary")
def training_summary():
    return get_training_summary()
