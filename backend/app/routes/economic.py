
from fastapi import APIRouter, Query
from app.services.economic_service import (
    get_economic_indicators,
    get_economic_history,
    get_cpi_inflation,
)

router = APIRouter(
    prefix="/api/economic",
    tags=["Economic Data"],
)


@router.get("/indicators")
async def economic_indicators():
    return await get_economic_indicators()


@router.get("/history/{key}")
async def economic_history(
    key: str,
    limit: int = Query(default=120, ge=1, le=1500),
):
    return await get_economic_history(key, limit)


@router.get("/inflation/cpi")
async def cpi_inflation():
    return await get_cpi_inflation()
