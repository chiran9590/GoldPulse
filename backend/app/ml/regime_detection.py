from pathlib import Path
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[2]
INPUT_FILE = BASE_DIR / "data" / "historical_gold_macro.csv"
OUTPUT_FILE = BASE_DIR / "data" / "gold_market_regimes.csv"


def detect_regimes(df):
    df = df.sort_values("date").copy()

    df["gold_return"] = (
        df["gold_close"].pct_change(fill_method=None) * 100
    )

    df["momentum_20"] = (
        df["gold_close"].pct_change(20, fill_method=None) * 100
    )

    df["sma_20"] = df["gold_close"].rolling(20).mean()
    df["sma_50"] = df["gold_close"].rolling(50).mean()

    df["volatility_30"] = (
        df["gold_return"].rolling(30).std() * np.sqrt(252)
    )

    df["volatility_threshold"] = (
        df["volatility_30"]
        .rolling(252, min_periods=126)
        .quantile(0.80)
        .shift(1)
    )

    conditions = [
        df["volatility_30"] > df["volatility_threshold"],
        (
            (df["gold_close"] > df["sma_50"])
            & (df["momentum_20"] > 0)
        ),
        (
            (df["gold_close"] < df["sma_50"])
            & (df["momentum_20"] < 0)
        ),
    ]

    choices = [
        "high_volatility",
        "bullish",
        "bearish",
    ]

    df["market_regime"] = np.select(
        conditions,
        choices,
        default="sideways",
    )

    required = [
        "sma_50",
        "momentum_20",
        "volatility_30",
        "volatility_threshold",
    ]

    df.loc[
        df[required].isna().any(axis=1),
        "market_regime",
    ] = "insufficient_data"

    return df


def main():
    print("Loading historical gold data...", flush=True)

    df = pd.read_csv(INPUT_FILE, parse_dates=["date"])

    print("Detecting market regimes...", flush=True)

    result = detect_regimes(df)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    result.to_csv(OUTPUT_FILE, index=False)

    print("\nREGIME COUNTS")
    print(result["market_regime"].value_counts())

    print("\nREGIME DISTRIBUTION (%)")
    print(
        result["market_regime"]
        .value_counts(normalize=True)
        .mul(100)
        .round(2)
    )

    print("\nYEARLY REGIME DISTRIBUTION (%)")

    yearly = pd.crosstab(
        result["date"].dt.year,
        result["market_regime"],
        normalize="index",
    ) * 100

    print(yearly.round(1).to_string())

    print("\n2023-2026 REGIMES")

    recent = result[
        result["date"] >= "2023-01-01"
    ]

    print(
        recent.groupby("market_regime")
        .agg(
            days=("date", "count"),
            average_gold_price=("gold_close", "mean"),
            average_volatility=("volatility_30", "mean"),
        )
        .round(2)
        .to_string()
    )

    print("\nSaved:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
