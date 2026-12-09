
from fastapi import APIRouter, Query, HTTPException
from app.services.market_service import get_gold_spot, get_gold_intraday
from app.services.candle_service import aggregate_candles
from app.services.dxy_service import get_dxy_spot, get_dxy_candles

router = APIRouter(
    prefix="/api/market",
    tags=["Market Data"]
)

@router.get("/instruments")
def get_instruments():
    return {
        "instruments": [
            {
                "symbol": "XAU/USD",
                "name": "Gold Spot",
                "description": "Gold priced in US Dollars"
            },
            {
                "symbol": "DXY",
                "name": "US Dollar Index",
                "description": "US Dollar strength against a currency basket"
            }
        ]
    }

@router.get("/status")
def market_status():
    return {
        "status": "pending",
        "message": "Live market data provider is not connected yet",
        "supported_instruments": ["XAU/USD", "DXY"]
    }

@router.get("/spot/xauusd")
async def gold_spot():
    return await get_gold_spot()

@router.get("/intraday/xauusd")
async def gold_intraday(hours: int = 24):
    return await get_gold_intraday(hours)

@router.get("/candles/xauusd")
async def gold_candles(
    interval: int = Query(default=60, ge=60, le=240),
    hours: int = Query(default=24, ge=1, le=48)
):
    if interval not in (60, 240):
        raise HTTPException(
            status_code=400,
            detail="Interval must be 60 or 240 minutes"
        )
    data = await get_gold_intraday(hours)
    candles = aggregate_candles(
        data["points"],
        interval
    )
    return {
        "symbol": "XAU/USD",
        "interval": f"{interval}m",
        "candles": candles,
        "count": len(candles),
        "source": "XAUS",
        "data_state": data["data_state"],
        "coverage_seconds": data["coverage_seconds"]
    }

@router.get("/spot/dxy")
async def dxy_spot():
    return await get_dxy_spot()

@router.get("/candles/dxy")
async def dxy_candles(
    interval: int = Query(default=60),
    hours: int = Query(default=24, ge=1, le=48)
):
    return await get_dxy_candles(interval, hours)
