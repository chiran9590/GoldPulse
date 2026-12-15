
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
from fastapi import HTTPException

BASE_DIR = Path(__file__).resolve().parents[2]
MATCH_FILE = BASE_DIR / "data" / "historical_pattern_matches.csv"

HORIZONS = {
    "Next session": {
        "return_column": "next_day_return_pct",
        "description": "Next trading session",
    },
    "Next five sessions": {
        "return_column": "next_week_return_pct",
        "description": "Next 5 trading sessions",
    },
}

DISTANCE_COLUMNS = [
    "average_match_distance",
    "median_match_distance",
    "worst_match_distance",
    "relative_match_distance",
]


def get_macro_freshness(row):
    cpi = row["cpi_staleness_days"]
    unemployment = row["unemployment_staleness_days"]

    if pd.isna(cpi) or pd.isna(unemployment):
        return "Unknown"

    if cpi > 30 or unemployment > 30:
        return "Stale"

    if cpi > 15 or unemployment > 15:
        return "Moderately stale"

    return "Fresh"


def get_horizon_data(df, horizon, config):
    matches = df[df["horizon"] == horizon].copy()

    if matches.empty:
        raise ValueError(f"No historical matches found for {horizon}")

    matches = matches.sort_values("similarity_rank")
    return_column = config["return_column"]

    returns = matches[return_column].dropna()
    directions = matches["historical_direction"].dropna()

    up_count = int((directions == 1).sum())
    down_count = int((directions == 0).sum())

    records = []

    for _, row in matches.iterrows():
        records.append({
            "rank": int(row["similarity_rank"]),
            "date": row["date"].strftime("%Y-%m-%d"),
            "distance": round(float(row["distance"]), 4),
            "cpi_staleness_days": (
                int(row["cpi_staleness_days"])
                if pd.notna(row["cpi_staleness_days"]) else None
            ),
            "unemployment_staleness_days": (
                int(row["unemployment_staleness_days"])
                if pd.notna(row["unemployment_staleness_days"]) else None
            ),
            "macro_freshness": get_macro_freshness(row),
            "historical_direction": (
                "UP" if int(row["historical_direction"]) == 1 else "DOWN"
            ),
            "next_day_return_pct": (
                round(float(row["next_day_return_pct"]), 4)
                if pd.notna(row["next_day_return_pct"]) else None
            ),
            "next_week_return_pct": (
                round(float(row["next_week_return_pct"]), 4)
                if pd.notna(row["next_week_return_pct"]) else None
            ),
        })

    distance_diagnostics = {}

    for column in DISTANCE_COLUMNS:
        if column in matches.columns:
            value = matches[column].iloc[0]
            distance_diagnostics[column] = (
                round(float(value), 4) if pd.notna(value) else None
            )

    return {
        "description": config["description"],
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
        "distance_diagnostics": distance_diagnostics,
        "matches": records,
    }


def get_latest_pattern_analysis():
    if not MATCH_FILE.exists():
        raise HTTPException(
            status_code=503,
            detail="Historical pattern results are unavailable. Run the pattern engine first.",
        )

    try:
        df = pd.read_csv(MATCH_FILE, parse_dates=["date", "query_date"])

        if df.empty:
            raise ValueError("Historical pattern results are empty.")

        required_columns = [
            "horizon",
            "query_date",
            "similarity_rank",
            "date",
            "distance",
            "historical_direction",
            "next_day_return_pct",
            "next_week_return_pct",
            "cpi_staleness_days",
            "unemployment_staleness_days",
        ]

        missing = [
            column for column in required_columns
            if column not in df.columns
        ]

        if missing:
            raise ValueError(f"Missing columns: {missing}")

        query_dates = df["query_date"].dropna().unique()

        if len(query_dates) != 1:
            raise ValueError("Inconsistent query dates in pattern results.")

        analysis = {
            horizon: get_horizon_data(df, horizon, config)
            for horizon, config in HORIZONS.items()
        }

        return {
            "status": "success",
            "analysis_as_of": pd.Timestamp(query_dates[0]).strftime("%Y-%m-%d"),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "instrument": "GC=F",
            "instrument_name": "COMEX Gold Futures",
            "historical_analysis": analysis,
            "disclaimer": (
                "These results describe historical market analogues. "
                "They are not predictions, calibrated probabilities, "
                "or guaranteed future outcomes."
            ),
        }

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Could not retrieve historical pattern analysis: {str(exc)}",
        )
