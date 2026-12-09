from typing import Literal

from fastapi import APIRouter, Query

from app.services.news_service import get_news


router = APIRouter(
    prefix="/api/news",
    tags=["Global News"],
)


@router.get("")
async def global_news(
    category: Literal[
        "all",
        "gold",
        "dollar",
        "central_bank",
        "inflation",
        "employment",
        "other",
    ] = Query(default="all"),
    limit: int = Query(default=40, ge=1, le=75),
):
    return await get_news(category=category, limit=limit)
