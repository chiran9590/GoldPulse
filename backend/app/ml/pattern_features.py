
from pathlib import Path
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[2]
INPUT_FILE = BASE_DIR / "data" / "historical_gold_macro.csv"
OUTPUT_FILE = BASE_DIR / "data" / "historical_pattern_features.csv"


def create_pattern_features(df):
    df = df.sort_values("date").copy()

    gold_return = df["gold_close"].pct_change(fill_method=None) * 100
    dxy = df["dxy_close"].ffill()

    features = pd.DataFrame(index=df.index)
    features["date"] = df["date"]

    features["gold_return_1d"] = gold_return
    features["gold_return_5d"] = df["gold_close"].pct_change(5, fill_method=None) * 100
    features["gold_return_20d"] = df["gold_close"].pct_change(20, fill_method=None) * 100
    features["gold_volatility_20d"] = gold_return.rolling(20).std()
    features["gold_volatility_50d"] = gold_return.rolling(50).std()

    for window in [20, 50, 100]:
        average = df["gold_close"].rolling(window).mean()
        features[f"gold_trend_{window}d"] = (
            (df["gold_close"] / average) - 1
        ) * 100

    dxy_return = dxy.pct_change(fill_method=None) * 100
    features["dxy_return_1d"] = dxy_return
    features["dxy_return_5d"] = dxy.pct_change(5, fill_method=None) * 100
    features["dxy_return_20d"] = dxy.pct_change(20, fill_method=None) * 100

    features["fed_funds_rate"] = df["fed_funds_rate"]
    features["fed_funds_change"] = df["fed_funds_rate"].diff()

    features["us_cpi_yoy"] = df["cpi_yoy"]
    features["cpi_yoy_change"] = df["cpi_yoy"].diff()

    features["unemployment_rate"] = df["unemployment_rate"]
    features["unemployment_change"] = df["unemployment_rate"].diff()

    features["cpi_staleness_days"] = (
        df["date"] - pd.to_datetime(df["cpi_available_date"])
    ).dt.days
    features["unemployment_staleness_days"] = (
        df["date"] - pd.to_datetime(df["unemployment_available_date"])
    ).dt.days

    features["us_employment_change"] = df["us_employment_change"]

    features["us_10y_yield"] = df["us_10y_yield"]
    features["us_10y_yield_change"] = df["us_10y_yield"].diff()

    features["vix_close"] = df["vix_close"]
    features["vix_change_5d"] = df["vix_close"].pct_change(
        5, fill_method=None
    ) * 100

    features["next_day_return_pct"] = df["next_day_return_pct"]
    features["next_week_return_pct"] = df["next_week_return_pct"]

    features["next_day_up"] = df["next_day_up"]
    features["next_week_up"] = df["next_week_up"]

    return features.replace([np.inf, -np.inf], np.nan)


def main():
    print("Loading historical macro dataset...", flush=True)

    df = pd.read_csv(INPUT_FILE, parse_dates=["date"])

    print("Creating historical pattern features...", flush=True)
    result = create_pattern_features(df)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT_FILE, index=False)

    print("\nPattern feature dataset created:", OUTPUT_FILE)
    print("Rows:", len(result))
    print("Columns:", len(result.columns))
    print("\nMissing values:")
    print(result.isna().sum()[lambda x: x > 0])
    print("\nLast five records:")
    print(result.tail().to_string(index=False))


if __name__ == "__main__":
    main()
