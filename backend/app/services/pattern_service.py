
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
from fastapi import HTTPException

BASE_DIR = Path(__file__).resolve().parents[2]
MATCH_FILE = BASE_DIR / "data" / "historical_hourly_pattern_matches.csv"

HORIZONS = [
    "Next Trading Session",
    "Next Day",
]


def get_horizon_data(df, horizon):
    matches = df[df["horizon"] == horizon].copy()

    if matches.empty:
        raise ValueError(f"No historical matches found for {horizon}")

    matches = matches.sort_values("similarity_rank")

    directions = matches["historical_direction"].dropna()
    returns = matches["historical_return_pct"].dropna()

    up_count = int((directions == 1).sum())
    down_count = int((directions == 0).sum())

    records = []

    for _, row in matches.iterrows():
        records.append({
            "rank": int(row["similarity_rank"]),
            "date": pd.Timestamp(row["historical_date"]).strftime("%Y-%m-%d"),
            "session": row["historical_session"],
            "session_area": row["historical_session_area"],
            "distance": round(float(row["distance"]), 4),
            "historical_direction": (
                "UP" if int(row["historical_direction"]) == 1 else "DOWN"
            ),
            "historical_return_pct": (
                round(float(row["historical_return_pct"]), 4)
                if pd.notna(row["historical_return_pct"]) else None
            ),
        })

    diagnostics = {}

    for column in [
        "average_match_distance",
        "relative_match_distance",
    ]:
        if column in matches.columns:
            value = matches[column].iloc[0]
            diagnostics[column] = (
                round(float(value), 4) if pd.notna(value) else None
            )

    return {
        "description": horizon,
        "query_time_utc": pd.Timestamp(
            matches["query_time_utc"].iloc[0]
        ).isoformat(),
        "target_session": matches["target_session"].iloc[0],
        "match_count": len(matches),
        "up_count": up_count,
        "down_count": down_count,
        "up_frequency": round(up_count / len(matches), 4),
        "average_return_pct": (
            round(float(returns.mean()), 4) if not returns.empty else None
        ),
        "median_return_pct": (
            round(float(returns.median()), 4) if not returns.empty else None
        ),
        "distance_diagnostics": diagnostics,
        "matches": records,
    }


def get_latest_pattern_analysis():
    if not MATCH_FILE.exists():
        raise HTTPException(
            status_code=503,
            detail="Hourly historical pattern results are unavailable. Run the refresh first.",
        )

    try:
        df = pd.read_csv(
            MATCH_FILE,
            parse_dates=["query_time_utc", "historical_date"],
        )

        if df.empty:
            raise ValueError("Hourly historical pattern results are empty.")

        required = [
            "horizon",
            "target_session",
            "query_time_utc",
            "similarity_rank",
            "historical_date",
            "historical_session",
            "historical_session_area",
            "distance",
            "historical_return_pct",
            "historical_direction",
        ]

        missing = [column for column in required if column not in df.columns]

        if missing:
            raise ValueError(f"Missing hourly pattern columns: {missing}")

        query_times = {}
        for horizon in HORIZONS:
            times = df.loc[
                df["horizon"] == horizon,
                "query_time_utc"
            ].dropna().unique()
            if len(times) != 1:
                raise ValueError(
                    f"Inconsistent query times for {horizon}."
                )
            query_times[horizon] = pd.Timestamp(times[0])

        analysis = {
            horizon: get_horizon_data(df, horizon)
            for horizon in HORIZONS
        }

        query_time = max(query_times.values())

        return {
            "status": "success",
            "analysis_as_of": query_time.strftime("%Y-%m-%d"),
            "query_time_utc": query_time.isoformat(),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "instrument": "GC=F",
            "instrument_name": "COMEX Gold Futures",
            "historical_analysis": analysis,
            "disclaimer": (
                "These results describe historical market analogues. "
                "Historical frequencies are not calibrated probabilities "
                "or guaranteed future outcomes."
            ),
        }

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Could not retrieve hourly historical pattern analysis: {str(exc)}",
        )
