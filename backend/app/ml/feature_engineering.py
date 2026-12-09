from pathlib import Path
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[2]
INPUT_FILE = BASE_DIR / "data" / "historical_gold_macro.csv"
OUTPUT_FILE = BASE_DIR / "data" / "historical_gold_features.csv"


def create_features(df):
    df = df.sort_values("date").copy()

    df["gold_return"] = df["gold_close"].pct_change(fill_method=None) * 100
    df["gold_range_pct"] = (
        (df["gold_high"] - df["gold_low"]) / df["gold_close"] * 100
    )
    df["gold_body_pct"] = (
        (df["gold_close"] - df["gold_open"]) / df["gold_open"] * 100
    )
    df["gold_volume_log"] = np.log1p(df["gold_volume"].clip(lower=0))

    for lag in [1, 2, 3, 5, 10, 20]:
        df[f"gold_return_lag_{lag}"] = df["gold_return"].shift(lag)

    for window in [5, 10, 20, 50]:
        sma = df["gold_close"].rolling(window).mean()
        df[f"gold_sma_ratio_{window}"] = (
            df["gold_close"] / sma - 1
        ) * 100

        df[f"gold_volatility_{window}"] = (
            df["gold_return"].rolling(window).std()
        )

    dxy_close = df["dxy_close"].ffill()
    dxy_return = dxy_close.pct_change(fill_method=None) * 100

    df["dxy_return"] = dxy_return

    for lag in [1, 2, 3, 5, 10]:
        df[f"dxy_return_lag_{lag}"] = dxy_return.shift(lag)

    for window in [5, 10, 20]:
        sma = dxy_close.rolling(window).mean()
        df[f"dxy_sma_ratio_{window}"] = (
            dxy_close / sma - 1
        ) * 100

    df["fed_funds_change"] = df["fed_funds_rate"].diff()
    df["cpi_change_pct"] = df["us_cpi"].pct_change(fill_method=None) * 100
    df["cpi_yoy_change"] = df["cpi_yoy"].diff()
    df["unemployment_change"] = df["unemployment_rate"].diff()
    df["payrolls_change"] = df["nonfarm_payrolls"].diff()
    df["us_10y_yield_change"] = df["us_10y_yield"].diff()

    # Market regime features
    df["regime_momentum_20"] = (
        df["gold_close"].pct_change(20, fill_method=None) * 100
    )
    sma_50 = df["gold_close"].rolling(50).mean()
    df["regime_sma50_distance"] = (
        (df["gold_close"] / sma_50) - 1
    ) * 100
    volatility_30 = (
        df["gold_return"].rolling(30).std() * np.sqrt(252)
    )
    volatility_threshold = (
        volatility_30
        .rolling(252, min_periods=126)
        .quantile(0.80)
        .shift(1)
    )
    valid_regime = (
        volatility_30.notna()
        & volatility_threshold.notna()
        & sma_50.notna()
        & df["regime_momentum_20"].notna()
    )
    high_volatility = volatility_30 > volatility_threshold
    bullish = (
        (df["gold_close"] > sma_50)
        & (df["regime_momentum_20"] > 0)
    )
    bearish = (
        (df["gold_close"] < sma_50)
        & (df["regime_momentum_20"] < 0)
    )
    df["regime_high_volatility"] = np.where(
        valid_regime,
        high_volatility.astype(float),
        np.nan,
    )
    df["regime_bullish"] = np.where(
        valid_regime,
        (~high_volatility & bullish).astype(float),
        np.nan,
    )
    df["regime_bearish"] = np.where(
        valid_regime,
        (~high_volatility & bearish).astype(float),
        np.nan,
    )
    df["regime_sideways"] = np.where(
        valid_regime,
        (~high_volatility & ~bullish & ~bearish).astype(float),
        np.nan,
    )
    df["regime_volatility_ratio"] = (
        volatility_30 / volatility_threshold
    )

    feature_columns = [
        c for c in df.columns
        if c not in {
            "date",
            "gold_open", "gold_high", "gold_low", "gold_close",
            "gold_volume",
            "dxy_open", "dxy_high", "dxy_low", "dxy_close", "dxy_volume",
            "next_day_return_pct", "next_week_return_pct",
            "next_day_up", "next_week_up",
        }
    ]

    target_columns = [
        "next_day_return_pct",
        "next_week_return_pct",
        "next_day_up",
        "next_week_up",
    ]

    return df[["date"] + feature_columns + target_columns]


def main():
    print("Loading historical dataset...", flush=True)

    df = pd.read_csv(INPUT_FILE, parse_dates=["date"])

    print("Creating features...", flush=True)
    result = create_features(df)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT_FILE, index=False)

    features = [
        c for c in result.columns
        if c not in {
            "date",
            "next_day_return_pct",
            "next_week_return_pct",
            "next_day_up",
            "next_week_up",
        }
    ]

    print("\nFeature dataset created:", OUTPUT_FILE)
    print("Rows:", len(result))
    print("Total columns:", len(result.columns))
    print("Input features:", len(features))
    print("\nMissing feature values:")
    print(result[features].isna().sum()[lambda x: x > 0])
    print("\nInfinite feature values:")
    print(np.isinf(result[features].select_dtypes(include=np.number)).sum().sum())
    print("\nLast five rows:")
    print(result.tail().to_string(index=False))


if __name__ == "__main__":
    main()
