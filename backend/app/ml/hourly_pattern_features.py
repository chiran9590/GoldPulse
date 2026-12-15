
from pathlib import Path
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[2]
HOURLY_FILE = BASE_DIR / "data" / "historical_gold_hourly.csv"
MACRO_FILE = BASE_DIR / "data" / "historical_gold_macro.csv"
OUTPUT_FILE = BASE_DIR / "data" / "historical_hourly_pattern_features.csv"


def create_hourly_features(hourly):
    df = hourly.sort_values("datetime_utc").copy()
    df["datetime_utc"] = pd.to_datetime(df["datetime_utc"], utc=True)

    previous_open = df["open"].shift(1)
    previous_high = df["high"].shift(1)
    previous_low = df["low"].shift(1)
    completed_close = df["close"].shift(1)
    previous_volume = df["volume"].shift(1)

    result = df[["datetime_et", "datetime_utc", "session_area"]].copy()

    bar_return = completed_close.pct_change(fill_method=None) * 100

    result["gold_return_bar"] = bar_return
    result["gold_range_pct"] = (
        (previous_high - previous_low) / completed_close * 100
    )
    result["gold_body_pct"] = (
        (completed_close - previous_open) / previous_open * 100
    )
    result["gold_volume_log"] = np.log1p(
        previous_volume.clip(lower=0)
    )

    for lag in [1, 2, 3, 5, 10, 20]:
        result[f"gold_return_lag_{lag}_bars"] = bar_return.shift(lag)

    for window in [3, 6, 12, 24, 48, 72]:
        result[f"gold_volatility_{window}_bars"] = (
            bar_return.rolling(window).std()
        )

        average = completed_close.rolling(window).mean()
        result[f"gold_sma_ratio_{window}_bars"] = (
            completed_close / average - 1
        ) * 100

    for window in [6, 12, 24, 48]:
        result[f"gold_momentum_{window}_bars"] = (
            completed_close.pct_change(window, fill_method=None) * 100
        )

    result["gold_session_area"] = df["session_area"]

    return result


def add_macro_features(features, hourly, macro):
    hourly_dates = pd.to_datetime(hourly["datetime_et"]).dt.normalize()

    left = features.copy()
    left["macro_reference_date"] = (
        hourly_dates - pd.Timedelta(days=1)
    ).values

    macro_columns = [
        "date",
        "dxy_close",
        "fed_funds_rate",
        "us_cpi",
        "cpi_yoy",
        "cpi_available_date",
        "unemployment_rate",
        "unemployment_available_date",
        "nonfarm_payrolls",
        "us_employment_change",
        "us_10y_yield",
        "average_hourly_earnings",
        "average_hourly_earnings_mom",
        "vix_close",
    ]

    available_columns = [
        column for column in macro_columns if column in macro.columns
    ]

    right = macro[available_columns].copy()
    right["date"] = pd.to_datetime(right["date"]).dt.normalize()
    right = right.rename(columns={"date": "macro_source_date"})

    left = left.sort_values("macro_reference_date")
    right = right.sort_values("macro_source_date")

    result = pd.merge_asof(
        left,
        right,
        left_on="macro_reference_date",
        right_on="macro_source_date",
        direction="backward",
    )

    result["dxy_close"] = result["dxy_close"].ffill()

    return result


def main():
    print("Loading hourly gold and macro data...", flush=True)

    hourly = pd.read_csv(HOURLY_FILE)
    macro = pd.read_csv(MACRO_FILE)

    print("Creating leakage-safe gold features...", flush=True)
    result = create_hourly_features(hourly)

    print("Aligning historical macro features...", flush=True)
    result = add_macro_features(result, hourly, macro)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT_FILE, index=False)

    print("\nFeature dataset:", OUTPUT_FILE)
    print("Rows:", len(result))
    print("Columns:", len(result.columns))

    print("\nMacro alignment check:")
    print(result[
        ["datetime_et", "macro_reference_date", "macro_source_date",
         "cpi_available_date", "unemployment_available_date"]
    ].tail(10).to_string(index=False))

    print("\nMissing values:")
    print(result.isna().sum()[lambda x: x > 0])

    print("\nLast five rows:")
    print(result.tail().to_string(index=False))


if __name__ == "__main__":
    main()
