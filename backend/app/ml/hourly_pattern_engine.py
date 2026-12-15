
from pathlib import Path
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"

FEATURE_FILE = DATA_DIR / "historical_hourly_pattern_features.csv"
OUTCOME_FILE = DATA_DIR / "historical_hourly_outcomes.csv"
OUTPUT_FILE = DATA_DIR / "historical_hourly_pattern_matches.csv"

EXCLUSION_DAYS = 20
MAX_QUERY_AGE_DAYS = 5
MATCH_COUNT = 20

FEATURES = [
    "gold_return_bar",
    "gold_range_pct",
    "gold_body_pct",
    "gold_volume_log",
    "gold_return_lag_1_bars",
    "gold_return_lag_2_bars",
    "gold_return_lag_3_bars",
    "gold_return_lag_5_bars",
    "gold_return_lag_10_bars",
    "gold_return_lag_20_bars",
    "gold_volatility_3_bars",
    "gold_sma_ratio_3_bars",
    "gold_volatility_6_bars",
    "gold_sma_ratio_6_bars",
    "gold_volatility_12_bars",
    "gold_sma_ratio_12_bars",
    "gold_volatility_24_bars",
    "gold_sma_ratio_24_bars",
    "gold_volatility_48_bars",
    "gold_sma_ratio_48_bars",
    "gold_volatility_72_bars",
    "gold_sma_ratio_72_bars",
    "gold_momentum_6_bars",
    "gold_momentum_12_bars",
    "gold_momentum_24_bars",
    "gold_momentum_48_bars",
    "dxy_close",
    "fed_funds_rate",
    "cpi_yoy",
    "unemployment_rate",
    "us_employment_change",
    "us_10y_yield",
    "vix_close",
]

WEIGHTS = {feature: 1.0 for feature in FEATURES}

for feature in [
    "gold_return_lag_1_bars",
    "gold_return_lag_5_bars",
    "gold_return_lag_20_bars",
    "gold_momentum_6_bars",
    "gold_momentum_12_bars",
    "gold_momentum_24_bars",
    "gold_momentum_48_bars",
]:
    WEIGHTS[feature] = 1.2


def next_session(reference):
    sessions = [
        ("Asia", "Asia/Tokyo", time(9, 0)),
        ("London", "Europe/London", time(8, 0)),
        ("New York", "America/New_York", time(8, 0)),
    ]

    candidates = []

    for name, zone, start_time in sessions:
        local_reference = reference.astimezone(ZoneInfo(zone))
        start_date = local_reference.date()

        for offset in range(3):
            day = start_date + timedelta(days=offset)
            local_start = datetime.combine(
                day, start_time, tzinfo=ZoneInfo(zone)
            )
            utc_start = local_start.astimezone(timezone.utc)

            if utc_start > reference:
                candidates.append((utc_start, name))

    if not candidates:
        raise ValueError("Could not determine the next trading session.")

    return min(candidates, key=lambda item: item[0])


def calculate_distances(history, query):
    reference = history[FEATURES].astype(float)
    query_values = query[FEATURES].astype(float)

    lower = reference.quantile(0.01)
    upper = reference.quantile(0.99)

    reference = reference.clip(lower=lower, upper=upper, axis=1)
    query_values = query_values.clip(lower=lower, upper=upper)

    median = reference.median()
    iqr = (reference.quantile(0.75) - reference.quantile(0.25))
    iqr = iqr.replace(0, 1).fillna(1)

    scaled_history = (reference - median) / iqr
    scaled_query = (query_values - median) / iqr

    weights = pd.Series(WEIGHTS).reindex(FEATURES)

    return np.sqrt(
        (((scaled_history - scaled_query) ** 2) * weights).sum(axis=1)
    )


def select_matches(history, query, target, query_date):
    required = FEATURES + [target]
    candidates = history.dropna(subset=required).copy()

    candidates = candidates[
        candidates["session_date"] < query_date - pd.Timedelta(
            days=EXCLUSION_DAYS
        )
    ]

    if len(candidates) < MATCH_COUNT:
        raise ValueError(
            f"Only {len(candidates)} valid historical candidates for {target}."
        )

    candidates["distance"] = calculate_distances(candidates, query)
    candidates = candidates.sort_values("distance")

    selected = []
    selected_dates = []

    for _, row in candidates.iterrows():
        candidate_date = row["session_date"]

        if all(
            abs((candidate_date - previous).days) >= EXCLUSION_DAYS
            for previous in selected_dates
        ):
            selected.append(row)
            selected_dates.append(candidate_date)

        if len(selected) == MATCH_COUNT:
            break

    if len(selected) < MATCH_COUNT:
        raise ValueError(
            f"Could only select {len(selected)} non-overlapping matches."
        )

    return pd.DataFrame(selected)


def get_query(features, target_start):
    snapshot_time = pd.Timestamp(target_start) - pd.Timedelta(hours=6)
    available = features[
        features["datetime_utc"] <= snapshot_time
    ]
    if available.empty:
        raise ValueError(
            f"No feature snapshot available for {target_start}"
        )
    row = available.iloc[-1]
    query_values = row[FEATURES]
    if query_values.isna().any():
        raise ValueError(
            f"Missing query features: "
            f"{query_values[query_values.isna()].index.tolist()}"
        )
    return query_values, pd.Timestamp(row["datetime_utc"])


def main():
    print("Loading hourly pattern data...", flush=True)

    features = pd.read_csv(
        FEATURE_FILE,
        parse_dates=["datetime_et", "datetime_utc"],
    )

    outcomes = pd.read_csv(
        OUTCOME_FILE,
        parse_dates=["session_date", "session_start_utc"],
    )

    features = features.sort_values("datetime_utc").reset_index(drop=True)
    outcomes = outcomes.sort_values("session_start_utc").reset_index(drop=True)

    missing = [name for name in FEATURES if name not in features.columns]
    if missing:
        raise ValueError(f"Missing hourly features: {missing}")

    missing = [name for name in FEATURES if name not in outcomes.columns]
    if missing:
        raise ValueError(f"Missing outcome features: {missing}")

    latest = features.iloc[-1]

    latest_time = pd.Timestamp(latest["datetime_utc"])
    if latest_time.tzinfo is None:
        latest_time = latest_time.tz_localize("UTC")

    reference_time = (latest_time + pd.Timedelta(hours=1)).to_pydatetime()

    age = (
        pd.Timestamp.now(tz="UTC") - latest_time
    ).total_seconds() / 86400

    if age < 0 or age > MAX_QUERY_AGE_DAYS:
        raise ValueError(
            f"Latest hourly data is stale: {latest_time}, "
            f"{age:.1f} days old."
        )

    next_start, next_name = next_session(reference_time)

    asia_zone = ZoneInfo("Asia/Tokyo")
    asia_reference = reference_time.astimezone(asia_zone)
    asia_candidates = []
    for offset in range(3):
        day = asia_reference.date() + timedelta(days=offset)
        local_start = datetime.combine(
            day,
            time(9, 0),
            tzinfo=asia_zone,
        )
        utc_start = local_start.astimezone(timezone.utc)
        if utc_start > reference_time:
            asia_candidates.append(utc_start)
    next_asia_start = min(asia_candidates)

    print(f"Latest hourly candle: {latest_time}", flush=True)
    print(f"Next session: {next_name} at {next_start}", flush=True)
    print(f"Next Asia session: {next_asia_start}", flush=True)

    configurations = [
        {
            "horizon": "Next Trading Session",
            "session_name": next_name,
            "target_start": next_start,
            "target": "session_return_pct",
            "direction": "session_up",
            "history": outcomes[
                outcomes["session_name"] == next_name
            ].copy(),
        },
        {
            "horizon": "Next Day",
            "session_name": "Asia",
            "target_start": next_asia_start,
            "target": "next_day_return_pct",
            "direction": "next_day_up",
            "history": outcomes[
                outcomes["session_name"] == "Asia"
            ].copy(),
        },
    ]

    results = []

    zones = {
        "Asia": "Asia/Tokyo",
        "London": "Europe/London",
        "New York": "America/New_York",
    }

    for config in configurations:
        print(f"Finding matches: {config['horizon']}", flush=True)

        query, query_time = get_query(features, config["target_start"])

        query_date = pd.Timestamp(
            config["target_start"]
            .astimezone(ZoneInfo(zones[config["session_name"]]))
            .date()
        )

        history = config["history"]

        matches = select_matches(
            history,
            query,
            config["target"],
            query_date,
        )

        reference_history = history.dropna(
            subset=FEATURES + [config["target"]]
        )

        reference_history = reference_history[
            reference_history["session_date"]
            < query_date - pd.Timedelta(days=EXCLUSION_DAYS)
        ]

        reference_distances = calculate_distances(
            reference_history, query
        )

        average_distance = matches["distance"].mean()
        median_reference = reference_distances.median()

        relative_distance = (
            average_distance / median_reference
            if median_reference > 0
            else np.nan
        )

        for rank, (_, match) in enumerate(matches.iterrows(), start=1):
            results.append({
                "horizon": config["horizon"],
                "target_session": config["session_name"],
                "query_time_utc": query_time,
                "similarity_rank": rank,
                "historical_session": match["session_name"],
                "historical_session_area": match["gold_session_area"],
                "historical_date": match["session_date"],
                "distance": match["distance"],
                "average_match_distance": average_distance,
                "relative_match_distance": relative_distance,
                "historical_return_pct": match[config["target"]],
                "historical_direction": int(match[config["direction"]]),
            })

    result = pd.DataFrame(results)
    result.to_csv(OUTPUT_FILE, index=False)

    print(f"\nHourly matches saved: {OUTPUT_FILE}", flush=True)
    print("\nMatch counts:")
    print(result.groupby(["horizon", "target_session"]).size())

    print("\nHistorical direction frequency:")
    print(
        result.groupby(["horizon", "target_session"])[
            "historical_direction"
        ].mean().round(3)
    )


if __name__ == "__main__":
    main()
