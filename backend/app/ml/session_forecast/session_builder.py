
from pathlib import Path
import pandas as pd

INPUT_FILE = Path("data/session_forecast/processed/xauusd_15m.parquet")
OUTPUT_DIR = Path("data/session_forecast/processed")
OUTPUT_FILE = OUTPUT_DIR / "xauusd_sessions.parquet"

NY_TZ = "America/New_York"

SESSION_WINDOWS = {
    "Asia": (18, 3, 540),
    "London": (3, 8, 300),
    "New York": (8, 17, 540),
}


def get_session_times(session_date, session_name):
    start_hour, end_hour, _ = SESSION_WINDOWS[session_name]

    date = pd.Timestamp(session_date).date()

    if session_name == "Asia":
        start_date = date - pd.Timedelta(days=1)
        end_date = date
    else:
        start_date = date
        end_date = date

    start_local = pd.Timestamp(
        f"{start_date} {start_hour:02d}:00"
    ).tz_localize(NY_TZ)

    end_local = pd.Timestamp(
        f"{end_date} {end_hour:02d}:00"
    ).tz_localize(NY_TZ)

    return (
        start_local.tz_convert("UTC"),
        end_local.tz_convert("UTC"),
        start_local,
        end_local,
    )


def build_sessions():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Missing input file: {INPUT_FILE}")

    candles = pd.read_parquet(INPUT_FILE)

    candles["candle_open_time_utc"] = pd.to_datetime(
        candles["candle_open_time_utc"], utc=True
    )

    candles["candle_close_time_utc"] = pd.to_datetime(
        candles["candle_close_time_utc"], utc=True
    )

    candles = candles.sort_values("candle_open_time_utc")

    latest_available_time = candles.loc[
        candles["is_closed"], "candle_close_time_utc"
    ].max()

    if pd.isna(latest_available_time):
        raise ValueError("No completed 15-minute candles found.")

    results = []

    grouped = candles[
        candles["session_name"].isin(SESSION_WINDOWS)
    ].groupby(["session_date", "session_name"], sort=True)

    for (session_date, session_name), group in grouped:
        group = group.sort_values("candle_open_time_utc")

        start_utc, end_utc, start_ny, end_ny = get_session_times(
            session_date, session_name
        )

        expected_minutes = SESSION_WINDOWS[session_name][2]
        expected_candles = expected_minutes // 15

        observed_minutes = int(group["minute_bar_count"].sum())
        coverage_pct = observed_minutes / expected_minutes * 100

        is_closed = end_utc <= latest_available_time
        is_usable = is_closed and coverage_pct >= 90

        results.append({
            "session_date": pd.Timestamp(session_date),
            "session_name": session_name,

            "session_start_time_utc": start_utc,
            "session_end_time_utc": end_utc,
            "session_start_time_ny": start_ny,
            "session_end_time_ny": end_ny,

            "open": group.iloc[0]["open"],
            "high": group["high"].max(),
            "low": group["low"].min(),
            "close": group.iloc[-1]["close"],

            "volume": group["volume"].sum(),

            "candle_count": len(group),
            "expected_candle_count": expected_candles,
            "minute_bar_count": observed_minutes,
            "expected_minutes": expected_minutes,
            "coverage_pct": coverage_pct,

            "return_pct": (
                group.iloc[-1]["close"] / group.iloc[0]["open"] - 1
            ) * 100,

            "range_pct": (
                (group["high"].max() - group["low"].min())
                / group.iloc[0]["open"]
            ) * 100,

            "is_closed": is_closed,
            "is_usable": is_usable,
        })

    sessions = pd.DataFrame(results)

    if sessions.empty:
        raise ValueError("No session records were generated.")

    sessions = sessions.sort_values(
        ["session_date", "session_start_time_utc"]
    ).reset_index(drop=True)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    sessions.to_parquet(OUTPUT_FILE, index=False, compression="snappy")

    print("\nSession dataset created")
    print(f"Output: {OUTPUT_FILE}")
    print(f"Total sessions: {len(sessions)}")
    print(f"Closed sessions: {sessions['is_closed'].sum()}")
    print(f"Usable sessions: {sessions['is_usable'].sum()}")
    print(f"Excluded sessions: {(~sessions['is_usable']).sum()}")

    print("\nSession counts:")
    print(sessions.groupby("session_name").size())

    print("\nUsable session counts:")
    print(
        sessions[sessions["is_usable"]]
        .groupby("session_name")
        .size()
    )

    print("\nCoverage statistics:")
    print(sessions.groupby("session_name")["coverage_pct"].describe())

    print("\nLatest sessions:")
    print(
        sessions[
            [
                "session_date",
                "session_name",
                "session_start_time_ny",
                "session_end_time_ny",
                "coverage_pct",
                "is_closed",
                "is_usable",
            ]
        ].tail(6).to_string(index=False)
    )


if __name__ == "__main__":
    build_sessions()
