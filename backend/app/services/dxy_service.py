
from datetime import datetime, timezone
from math import isfinite

import httpx
from fastapi import HTTPException

YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/DX-Y.NYB"


async def fetch_dxy_data(hours: int = 24):
    if hours < 1 or hours > 48:
        raise HTTPException(
            status_code=400,
            detail="Hours must be between 1 and 48"
        )

    params = {
        "range": "5d",
        "interval": "5m"
    }

    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(
                YAHOO_URL,
                params=params,
                headers=headers
            )
            response.raise_for_status()
            data = response.json()

        result = data.get("chart", {}).get("result")

        if not result:
            raise HTTPException(
                status_code=502,
                detail="No DXY data returned by Yahoo Finance"
            )

        result = result[0]

        now = int(datetime.now(timezone.utc).timestamp())
        cutoff = now - hours * 3600

        timestamps = result.get("timestamp") or []

        valid_indices = [
            i for i, timestamp in enumerate(timestamps)
            if timestamp is not None
            and cutoff <= int(timestamp) <= now + 300
        ]

        result["timestamp"] = [
            timestamps[i] for i in valid_indices
        ]

        quote_list = result.get("indicators", {}).get("quote", [])

        for quote in quote_list:
            for key, values in quote.items():
                if isinstance(values, list):
                    quote[key] = [
                        values[i] for i in valid_indices
                        if i < len(values)
                    ]

        return result

    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve DXY data from Yahoo Finance"
        )


def extract_dxy_candles(result, interval_minutes: int):
    timestamps = result.get("timestamp") or []

    quote = result.get("indicators", {}).get("quote", [{}])[0]

    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []

    interval_seconds = interval_minutes * 60
    grouped = {}

    for i, timestamp in enumerate(timestamps):
        if i >= min(len(opens), len(highs), len(lows), len(closes)):
            continue

        values = [opens[i], highs[i], lows[i], closes[i]]

        if any(value is None for value in values):
            continue

        open_price, high_price, low_price, close_price = map(float, values)

        if not all(isfinite(value) for value in (
            open_price, high_price, low_price, close_price
        )):
            continue

        timestamp = int(timestamp)
        bucket = (timestamp // interval_seconds) * interval_seconds

        grouped.setdefault(bucket, []).append({
            "time": timestamp,
            "open": open_price,
            "high": high_price,
            "low": low_price,
            "close": close_price
        })

    candles = []

    for bucket in sorted(grouped):
        records = sorted(grouped[bucket], key=lambda item: item["time"])

        candles.append({
            "time": bucket,
            "open": records[0]["open"],
            "high": max(item["high"] for item in records),
            "low": min(item["low"] for item in records),
            "close": records[-1]["close"],
            "observations": len(records),
            "first_observation_time": records[0]["time"],
            "last_observation_time": records[-1]["time"]
        })

    return candles


async def get_dxy_spot():
    result = await fetch_dxy_data(24)

    meta = result.get("meta", {})
    price = meta.get("regularMarketPrice")

    if price is None:
        raise HTTPException(
            status_code=502,
            detail="DXY price missing from Yahoo Finance response"
        )

    updated_timestamp = meta.get("regularMarketTime")

    updated_at = (
        datetime.fromtimestamp(updated_timestamp, timezone.utc)
        if updated_timestamp
        else datetime.now(timezone.utc)
    )

    age_seconds = max(
        0,
        int((datetime.now(timezone.utc) - updated_at).total_seconds())
    )

    return {
        "symbol": "DXY",
        "name": "US Dollar Index",
        "price": price,
        "currency": "index points",
        "updated_at": updated_at.isoformat(),
        "data_state": {
            "status": "fresh" if age_seconds <= 900 else "delayed",
            "source": "Yahoo Finance",
            "age_seconds": age_seconds
        },
        "source": "Yahoo Finance"
    }


async def get_dxy_candles(interval: int = 60, hours: int = 24):
    if interval not in (60, 240):
        raise HTTPException(
            status_code=400,
            detail="Interval must be 60 or 240 minutes"
        )

    result = await fetch_dxy_data(hours)
    candles = extract_dxy_candles(result, interval)

    if not candles:
        raise HTTPException(
            status_code=502,
            detail="No valid DXY candle observations available in the requested time window"
        )

    first_time = candles[0]["first_observation_time"]
    latest_time = candles[-1]["last_observation_time"]

    age_seconds = max(
        0,
        int(datetime.now(timezone.utc).timestamp() - latest_time)
    )

    return {
        "symbol": "DXY",
        "interval": f"{interval}m",
        "candles": candles,
        "count": len(candles),
        "source": "Yahoo Finance",
        "data_state": {
            "status": "fresh" if age_seconds <= 900 else "delayed",
            "source": "Yahoo Finance",
            "age_seconds": age_seconds,
            "as_of": datetime.fromtimestamp(
                latest_time, timezone.utc
            ).isoformat()
        },
        "coverage_seconds": latest_time - first_time
    }
