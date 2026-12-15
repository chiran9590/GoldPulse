
from pathlib import Path
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
INPUT_FILE = DATA_DIR / "historical_pattern_features.csv"
MACRO_FILE = DATA_DIR / "historical_gold_macro.csv"
OUTPUT_FILE = DATA_DIR / "historical_pattern_matches.csv"

START_DATE = pd.Timestamp("2012-01-01")
EXCLUSION_SESSIONS = 20
MAX_QUERY_AGE_DAYS = 5

CONFIGS = {
    "Next session": {
        "target_up": "next_day_up",
        "target_return": "next_day_return_pct",
        "match_count": 40,
        "features": [
            "gold_return_1d",
            "gold_return_5d",
            "gold_volatility_20d",
            "gold_trend_20d",
            "dxy_return_5d",
            "dxy_return_20d",
            "fed_funds_rate",
            "us_cpi_yoy",
            "unemployment_rate",
            "employment_change_pct",
            "us_10y_yield",
            "vix_close",
            "vix_change_5d",
        ],
    },
    "Next five sessions": {
        "target_up": "next_week_up",
        "target_return": "next_week_return_pct",
        "match_count": 20,
        "features": [
            "gold_return_1d",
            "gold_return_5d",
            "gold_volatility_20d",
            "gold_trend_20d",
            "dxy_return_5d",
            "dxy_return_20d",
            "fed_funds_rate",
            "us_cpi_yoy",
            "unemployment_rate",
            "employment_change_pct",
            "us_10y_yield",
            "vix_close",
            "vix_change_5d",
        ],
    },
}

BASE_WEIGHTS = {
    "gold_return_1d": 1.0,
    "gold_return_5d": 1.2,
    "gold_volatility_20d": 1.0,
    "gold_trend_20d": 1.2,
    "dxy_return_5d": 1.0,
    "dxy_return_20d": 1.0,
    "fed_funds_rate": 1.0,
    "us_cpi_yoy": 1.0,
    "unemployment_rate": 1.0,
    "employment_change_pct": 0.8,
    "us_10y_yield": 1.0,
    "vix_close": 1.0,
    "vix_change_5d": 0.8,
}


def load_data():
    features = pd.read_csv(INPUT_FILE, parse_dates=["date"])
    macro = pd.read_csv(MACRO_FILE, parse_dates=["date"])

    features = features.sort_values("date").copy()
    macro = macro.sort_values("date").copy()

    updates = (
        macro["nonfarm_payrolls"].notna()
        & macro["nonfarm_payrolls"].ne(
            macro["nonfarm_payrolls"].shift()
        )
    )

    payroll = macro.loc[
        updates, ["date", "nonfarm_payrolls"]
    ].copy()

    payroll["employment_change_pct"] = (
        payroll["nonfarm_payrolls"].pct_change(fill_method=None) * 100
    )

    payroll_series = (
        payroll.set_index("date")["employment_change_pct"]
        .reindex(features["date"])
        .ffill()
    )

    features["employment_change_pct"] = payroll_series.to_numpy()

    return features.replace([np.inf, -np.inf], np.nan)


def calculate_distances(history, query, feature_names):
    reference = history[feature_names].astype(float)
    query_values = query[feature_names].astype(float)

    lower = reference.quantile(0.01)
    upper = reference.quantile(0.99)
    reference = reference.clip(lower=lower, upper=upper, axis=1)
    query_values = query_values.clip(lower=lower, upper=upper)

    median = reference.median()
    iqr = reference.quantile(0.75) - reference.quantile(0.25)
    iqr = iqr.replace(0, 1).fillna(1)

    scaled_history = (reference - median) / iqr
    scaled_query = (query_values - median) / iqr

    weights = pd.Series(BASE_WEIGHTS).reindex(feature_names)

    distances = np.sqrt(
        (((scaled_history - scaled_query) ** 2) * weights).sum(axis=1)
    )

    return distances


def select_matches(df, query_index, config):
    features = config["features"]
    target_return = config["target_return"]
    match_count = config["match_count"]

    query = df.loc[query_index]
    history_end = query_index - EXCLUSION_SESSIONS

    if history_end <= 0:
        raise ValueError("Insufficient historical data.")

    history = df.iloc[:history_end].copy()

    required = features + [target_return]
    history = history.dropna(subset=required)

    if len(history) < match_count:
        raise ValueError(
            f"Only {len(history)} valid historical candidates; "
            f"{match_count} required."
        )

    distances = calculate_distances(history, query, features)

    candidates = history.copy()
    candidates["distance"] = distances
    candidates = candidates.dropna(subset=["distance"])
    candidates = candidates.sort_values("distance")

    selected = []
    selected_indices = []

    for index, row in candidates.iterrows():
        if all(
            abs(index - previous) >= EXCLUSION_SESSIONS
            for previous in selected_indices
        ):
            selected.append(row)
            selected_indices.append(index)

        if len(selected) == match_count:
            break

    if len(selected) < match_count:
        raise ValueError(
            f"Could only select {len(selected)} non-overlapping matches; "
            f"{match_count} required."
        )

    return pd.DataFrame(selected)


def main():
    print("Loading historical pattern data...", flush=True)
    df = load_data()

    df = df.sort_values("date").reset_index(drop=True)
    df = df[df["date"] >= START_DATE].reset_index(drop=True)

    if df.empty:
        raise ValueError("No historical data available after start date.")

    query_index = len(df) - 1
    query = df.iloc[query_index]

    gold_date = query["date"]
    calendar_age = (
        pd.Timestamp.now().normalize() - pd.Timestamp(gold_date).normalize()
    ).days

    if calendar_age < 0 or calendar_age > MAX_QUERY_AGE_DAYS:
        raise ValueError(
            f"Latest gold data is stale: {gold_date.date()}, "
            f"{calendar_age} calendar days old."
        )

    print(f"Latest query date: {gold_date.date()}", flush=True)

    output = []

    for horizon, config in CONFIGS.items():
        print(f"Finding matches: {horizon}", flush=True)

        features = config["features"]
        missing = [
            feature for feature in features
            if feature not in df.columns
        ]

        if missing:
            raise ValueError(
                f"Missing features for {horizon}: {missing}"
            )

        missing_query = [
            feature for feature in features
            if pd.isna(query[feature])
        ]

        if missing_query:
            raise ValueError(
                f"Latest query has missing features for {horizon}: "
                f"{missing_query}"
            )

        matches = select_matches(df, query_index, config)

        distances = matches["distance"]
        average_distance = distances.mean()
        median_distance = distances.median()
        worst_distance = distances.max()

        history = df.iloc[:query_index - EXCLUSION_SESSIONS]
        candidate_history = history.dropna(
            subset=features + [config["target_return"]]
        )

        reference_distances = calculate_distances(
            candidate_history, query, features
        )

        relative_distance = (
            average_distance / reference_distances.median()
            if reference_distances.median() > 0
            else np.nan
        )

        for rank, (_, match) in enumerate(matches.iterrows(), start=1):
            cpi_staleness = query.get("cpi_staleness_days", np.nan)
            unemployment_staleness = query.get(
                "unemployment_staleness_days", np.nan
            )

            output.append({
                "horizon": horizon,
                "query_date": gold_date,
                "similarity_rank": rank,
                "date": match["date"],
                "distance": match["distance"],
                "average_match_distance": average_distance,
                "median_match_distance": median_distance,
                "worst_match_distance": worst_distance,
                "relative_match_distance": relative_distance,
                "cpi_staleness_days": cpi_staleness,
                "unemployment_staleness_days": unemployment_staleness,
                "historical_direction": int(
                    match[config["target_up"]]
                ),
                "next_day_return_pct": match["next_day_return_pct"],
                "next_week_return_pct": match["next_week_return_pct"],
                "next_day_up": match["next_day_up"],
                "next_week_up": match["next_week_up"],
            })

    result = pd.DataFrame(output)
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT_FILE, index=False)

    print("\nHistorical matches generated:", OUTPUT_FILE)
    print(result.groupby("horizon").size())
    print("\nDistance diagnostics:")
    print(
        result.groupby("horizon")[
            [
                "average_match_distance",
                "median_match_distance",
                "worst_match_distance",
                "relative_match_distance",
            ]
        ].first().round(4)
    )


if __name__ == "__main__":
    main()
