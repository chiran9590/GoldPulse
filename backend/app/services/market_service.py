
import httpx
from fastapi import HTTPException

XAUS_URL = "https://xaus.com/api/v1/spot"

async def get_gold_spot():
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(XAUS_URL)
            response.raise_for_status()
            data = response.json()

        price = data.get("spot_usd_oz")

        if price is None:
            raise HTTPException(
                status_code=502,
                detail="Gold price missing from provider response"
            )

        return {
            "symbol": "XAU/USD",
            "price": price,
            "currency": "USD",
            "unit": "troy ounce",
            "updated_at": data.get("updated_at"),
            "data_state": data.get("data_state"),
            "source": "XAUS"
        }

    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve gold data from XAUS"
        )

async def get_gold_intraday(hours: int = 24):
    if hours < 1 or hours > 48:
        raise HTTPException(
            status_code=400,
            detail="Hours must be between 1 and 48"
        )
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(
                "https://xaus.com/api/v1/intraday",
                params={
                    "symbol": "xau",
                    "hours": hours
                }
            )
            response.raise_for_status()
            data = response.json()
        return {
            "symbol": "XAU/USD",
            "interval": "5m",
            "requested_hours": hours,
            "points": data.get("points", []),
            "data_state": data.get("data_state"),
            "coverage_seconds": data.get("coverage_seconds"),
            "source": "XAUS"
        }
    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve gold intraday data"
        )
