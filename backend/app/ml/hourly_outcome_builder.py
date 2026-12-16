
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[2]
HOURLY_FILE = BASE_DIR / "data" / "historical_gold_hourly.csv"
FEATURE_FILE = BASE_DIR / "data" / "historical_hourly_pattern_features.csv"
OUTPUT_FILE = BASE_DIR / "data" / "historical_hourly_outcomes.csv"

SESSIONS = {
    "Asia": ("Asia/Tokyo", 9),
    "London": ("Europe/London", 8),
    "New York": ("America/New_York", 8),
}


def build_session_outcomes(hourly, features):
    hourly["datetime_utc"] = pd.to_datetime(hourly["datetime_utc"], utc=True)
    features["datetime_utc"] = pd.to_datetime(features["datetime_utc"], utc=True)

    feature_columns = [
        c for c in features.columns
        if c not in ["datetime_et", "datetime_utc", "session_area"]
    ]

    feature_lookup = features.set_index("datetime_utc")[feature_columns]

    outcomes = []

    for name, (timezone, opening_hour) in SESSIONS.items():
        local = hourly["datetime_utc"].dt.tz_convert(timezone)

        selected = hourly.copy()
        selected["local_date"] = local.dt.date
        selected["local_hour"] = local.dt.hour

        selected = selected[
            (selected["local_hour"] >= opening_hour) &
            (selected["local_hour"] < opening_hour + 9)
        ]

        for session_date, group in selected.groupby("local_date"):
            group = group.sort_values("datetime_utc")

            if group["local_hour"].tolist() != list(range(opening_hour, opening_hour + 9)):
                continue

            first = group.iloc[0]
            last = group.iloc[-1]

            start_utc = first["datetime_utc"]
            snapshot_time = start_utc - pd.Timedelta(hours=6)
            available_features = feature_lookup.index[
                feature_lookup.index <= snapshot_time
            ]
            if len(available_features) == 0:
                continue
            feature_time = available_features.max()
            feature = feature_lookup.loc[feature_time]

            outcomes.append({
                "session_name": name,
                "session_date": str(session_date),
                "session_start_utc": start_utc,
                "session_open": first["open"],
                "session_close": last["close"],
                "session_return_pct": (
                    last["close"] / first["open"] - 1
                ) * 100,
                "session_up": int(last["close"] > first["open"]),
                **feature.to_dict(),
            })

    result = pd.DataFrame(outcomes)
    result = result.sort_values("session_start_utc").reset_index(drop=True)

    return result


def add_next_new_york_day_target(result):
    new_york = result[result["session_name"] == "New York"].copy()
    new_york = new_york.sort_values("session_start_utc").reset_index(drop=True)

    new_york["next_new_york_start_utc"] = new_york["session_start_utc"].shift(-1)
    new_york["next_new_york_open"] = new_york["session_open"].shift(-1)

    new_york["next_day_return_pct"] = (
        new_york["next_new_york_open"] / new_york["session_open"] - 1
    ) * 100

    new_york["next_day_up"] = (
        new_york["next_day_return_pct"] > 0
    ).astype("Int64")

    return new_york


def main():
    print("Loading hourly data and features...", flush=True)

    hourly = pd.read_csv(HOURLY_FILE)
    features = pd.read_csv(FEATURE_FILE)

    print("Building complete session outcomes...", flush=True)
    result = build_session_outcomes(hourly, features)

    new_york = add_next_new_york_day_target(result)

    new_york_targets = new_york[
        ["session_start_utc", "next_day_return_pct", "next_day_up"]
    ].copy()

    result = result.merge(
        new_york_targets,
        on="session_start_utc",
        how="left",
    )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT_FILE, index=False)

    print("\nOutput:", OUTPUT_FILE)
    print("Total complete sessions:", len(result))
    print("\nSession counts:")
    print(result["session_name"].value_counts().to_string())

    print("\nNew York next-day targets:", result["next_day_return_pct"].notna().sum())
    print("\nMissing target values:")
    print(result[["session_return_pct", "next_day_return_pct"]].isna().sum())

    print("\nLatest records:")
    print(result.tail(5)[
        ["session_name", "session_date", "session_return_pct",
         "next_day_return_pct"]
    ].to_string(index=False))


if __name__ == "__main__":
    main()
