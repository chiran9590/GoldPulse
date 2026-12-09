
import asyncio
from datetime import date

import httpx
from fastapi import HTTPException

from app.config import settings

FRED_URL = "https://api.stlouisfed.org/fred/series/observations"

INDICATORS = {
    "fed_funds_rate": {
        "name": "Federal Funds Rate",
        "series_id": "FEDFUNDS",
        "unit": "%",
    },
    "us_cpi": {
        "name": "US CPI",
        "series_id": "CPIAUCSL",
        "unit": "Index",
    },
    "unemployment_rate": {
        "name": "Unemployment Rate",
        "series_id": "UNRATE",
        "unit": "%",
    },
    "nonfarm_payrolls": {
        "name": "Non-Farm Payrolls",
        "series_id": "PAYEMS",
        "unit": "Thousands of jobs",
    },
    "us_10y_yield": {
        "name": "US 10-Year Treasury Yield",
        "series_id": "DGS10",
        "unit": "%",
    },
}


async def fetch_indicator(client, key, indicator):
    response = await client.get(
        FRED_URL,
        params={
            "series_id": indicator["series_id"],
            "api_key": settings.fred_api_key,
            "file_type": "json",
            "sort_order": "desc",
            "limit": 2,
        },
    )
    response.raise_for_status()

    observations = response.json().get("observations", [])

    valid = [
        item for item in observations
        if item.get("value") not in (None, ".", "")
    ]

    if not valid:
        return {
            "key": key,
            **indicator,
            "value": None,
            "previous_value": None,
            "change": None,
            "observation_date": None,
            "status": "unavailable",
        }

    latest = valid[0]
    previous = valid[1] if len(valid) > 1 else None

    value = float(latest["value"])
    previous_value = (
        float(previous["value"]) if previous else None
    )

    return {
        "key": key,
        **indicator,
        "value": value,
        "previous_value": previous_value,
        "change": (
            round(value - previous_value, 4)
            if previous_value is not None else None
        ),
        "observation_date": latest["date"],
        "status": "available",
    }


async def get_economic_indicators():
    if not settings.fred_api_key:
        raise HTTPException(
            status_code=503,
            detail="FRED_API_KEY is missing from backend .env",
        )

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            tasks = [
                fetch_indicator(client, key, indicator)
                for key, indicator in INDICATORS.items()
            ]

            results = await asyncio.gather(
                *tasks,
                return_exceptions=True,
            )

        indicators = []

        for (key, indicator), result in zip(
            INDICATORS.items(), results
        ):
            if isinstance(result, Exception):
                indicators.append({
                    "key": key,
                    **indicator,
                    "value": None,
                    "previous_value": None,
                    "change": None,
                    "observation_date": None,
                    "status": "error",
                    "error": str(result),
                })
            else:
                indicators.append(result)

        return {
            "source": "Federal Reserve Economic Data (FRED)",
            "indicators": indicators,
        }

    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"FRED data request failed: {str(exc)}",
        )


async def get_economic_history(key: str, limit: int = 120):
    if not settings.fred_api_key:
        raise HTTPException(
            status_code=503,
            detail="FRED_API_KEY is missing from backend .env",
        )

    indicator = INDICATORS.get(key)

    if not indicator:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown economic indicator: {key}",
        )

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                FRED_URL,
                params={
                    "series_id": indicator["series_id"],
                    "api_key": settings.fred_api_key,
                    "file_type": "json",
                    "sort_order": "desc",
                    "limit": limit,
                },
            )
            response.raise_for_status()

        observations = response.json().get("observations", [])

        history = [
            {
                "time": item["date"],
                "value": float(item["value"]),
            }
            for item in observations
            if item.get("value") not in (None, ".", "")
        ]

        history.reverse()

        return {
            "key": key,
            "name": indicator["name"],
            "series_id": indicator["series_id"],
            "unit": indicator["unit"],
            "source": "FRED",
            "count": len(history),
            "observations": history,
        }

    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"FRED history request failed: {str(exc)}",
        )


async def get_cpi_inflation():
    if not settings.fred_api_key:
        raise HTTPException(
            status_code=503,
            detail="FRED_API_KEY is missing from backend .env",
        )

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                FRED_URL,
                params={
                    "series_id": "CPIAUCSL",
                    "api_key": settings.fred_api_key,
                    "file_type": "json",
                    "sort_order": "desc",
                    "limit": 36,
                },
            )
            response.raise_for_status()

        observations = response.json().get("observations", [])

        valid = [
            item for item in observations
            if item.get("value") not in (None, ".", "")
        ]

        if not valid:
            return {
                "name": "US CPI Year-over-Year Inflation",
                "status": "unavailable",
                "inflation_rate": None,
                "current_cpi": None,
                "previous_cpi": None,
                "current_date": None,
                "comparison_date": None,
                "source": "FRED",
            }

        comparison = None
        latest = None

        for item in valid:
            current_date = date.fromisoformat(item["date"])
            target_date = date(
                current_date.year - 1,
                current_date.month,
                1,
            )

            previous = next(
                (
                    observation
                    for observation in valid
                    if observation["date"] == target_date.isoformat()
                ),
                None,
            )

            if previous:
                latest = item
                comparison = previous
                break

        if not latest or not comparison:
            return {
                "name": "US CPI Year-over-Year Inflation",
                "status": "unavailable",
                "inflation_rate": None,
                "current_cpi": None,
                "previous_cpi": None,
                "current_date": None,
                "comparison_date": None,
                "source": "FRED",
            }

        current_cpi = float(latest["value"])
        previous_cpi = float(comparison["value"])

        inflation_rate = (
            (current_cpi / previous_cpi) - 1
        ) * 100

        return {
            "name": "US CPI Year-over-Year Inflation",
            "status": "available",
            "inflation_rate": round(inflation_rate, 2),
            "current_cpi": current_cpi,
            "previous_cpi": previous_cpi,
            "current_date": latest["date"],
            "comparison_date": comparison["date"],
            "source": "FRED",
        }

    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"FRED CPI inflation request failed: {str(exc)}",
        )
