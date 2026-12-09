
from collections import defaultdict

def aggregate_candles(points, interval_minutes):
    interval_seconds = interval_minutes * 60
    expected_observations = interval_minutes // 5
    grouped = defaultdict(list)

    for point in points:
        timestamp = int(point["t"])
        price = float(point["p"])

        bucket = (timestamp // interval_seconds) * interval_seconds
        grouped[bucket].append({
            "time": timestamp,
            "price": price
        })

    candles = []

    for bucket in sorted(grouped):
        records = sorted(grouped[bucket], key=lambda x: x["time"])
        prices = [record["price"] for record in records]

        candles.append({
            "time": bucket,
            "open": prices[0],
            "high": max(prices),
            "low": min(prices),
            "close": prices[-1],
            "observations": len(prices),
            "expected_observations": expected_observations,
            "complete": len(prices) >= expected_observations
        })

    return candles
