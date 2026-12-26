from fastapi import APIRouter, HTTPException

from app.services.xauusd_forecast_service import (
    get_xauusd_forecast,
)

router = APIRouter(
    prefix="/api/xauusd",
    tags=["XAUUSD Session Forecast"],
)


@router.get("/forecast")
def xauusd_forecast():
    try:
        return get_xauusd_forecast()
    except (FileNotFoundError, ValueError) as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        )
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"XAUUSD forecast failed: {error}",
        )
