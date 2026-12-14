
from datetime import datetime, timezone
from math import isfinite

import httpx
from fastapi import HTTPException

YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/GC=F"


async def fetch_gold_data(hours: int = 24):
    if hours < 1 or hours > 48:
        raise HTTPException(status_code=400, detail="Hours must be between 1 and 48")

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(
                YAHOO_URL,
                params={"range": "5d", "interval": "5m"},
                headers={"User-Agent": "Mozilla/5.0"}
            )
            response.raise_for_status()
            data = response.json()

        result = data.get("chart", {}).get("result")

        if not result:
            raise HTTPException(status_code=502, detail="No GC=F data returned by Yahoo Finance")

        result = result[0]
        timestamps = result.get("timestamp") or []
        quote = result.get("indicators", {}).get("quote", [{}])[0]

        opens = quote.get("open") or []
        highs = quote.get("high") or []
        lows = quote.get("low") or []
        closes = quote.get("close") or []

        all_candles = []

        for i, timestamp in enumerate(timestamps):
            if timestamp is None:
                continue

            if i >= min(len(opens), len(highs), len(lows), len(closes)):
                continue

            values = [opens[i], highs[i], lows[i], closes[i]]

            if any(value is None for value in values):
                continue

            values = list(map(float, values))

            if not all(isfinite(value) for value in values):
                continue

            all_candles.append({
                "time": int(timestamp),
                "open": values[0],
                "high": values[1],
                "low": values[2],
                "close": values[3]
            })

        if not all_candles:
            raise HTTPException(status_code=502, detail="No valid GC=F candles available")

        all_candles.sort(key=lambda item: item["time"])

        latest_time = all_candles[-1]["time"]
        cutoff = latest_time - hours * 3600

        candles = [
            candle for candle in all_candles
            if candle["time"] >= cutoff
        ]

        now = int(datetime.now(timezone.utc).timestamp())
        age_seconds = max(0, now - latest_time)

        return {
            "candles": candles,
            "data_state": {
                "status": "fresh" if age_seconds <= 900 else "delayed",
                "source": "Yahoo Finance",
                "age_seconds": age_seconds,
                "as_of": datetime.fromtimestamp(latest_time, timezone.utc).isoformat()
            },
            "coverage_seconds": latest_time - candles[0]["time"]
        }

    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve GC=F data from Yahoo Finance"
        )


async def get_gold_spot():
    result = await fetch_gold_data(24)
    latest = result["candles"][-1]

    return {
        "symbol": "GC=F",
        "name": "COMEX Gold Futures",
        "price": latest["close"],
        "currency": "USD",
        "unit": "troy ounce",
        "updated_at": result["data_state"]["as_of"],
        "data_state": result["data_state"],
        "source": "Yahoo Finance"
    }


async def get_gold_intraday(hours: int = 24):
    result = await fetch_gold_data(hours)

    return {
        "symbol": "GC=F",
        "interval": "5m",
        "requested_hours": hours,
        "candles": result["candles"],
        "data_state": result["data_state"],
        "coverage_seconds": result["coverage_seconds"],
        "source": "Yahoo Finance"
    }
