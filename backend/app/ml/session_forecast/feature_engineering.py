
from pathlib import Path

import numpy as np
import pandas as pd


DATA_DIR = Path("data/session_forecast/processed")

SESSION_FILE = DATA_DIR / "xauusd_session_targets.parquet"
OUTPUT_FILE = DATA_DIR / "xauusd_session_features.parquet"

TIMEFRAME_FILES = {
    "15m": DATA_DIR / "xauusd_15m.parquet",
    "1h": DATA_DIR / "xauusd_1h.parquet",
    "4h": DATA_DIR / "xauusd_4h.parquet",
}

SESSION_IDS = {
    "Asia": 0,
    "London": 1,
    "New York": 2,
}


def add_technical_indicators(df):
    df = df.copy().sort_values("candle_open_time_utc")

    open_price = df["open"]
    high = df["high"]
    low = df["low"]
    close = df["close"]
    volume = df["volume"]

    df["return_1"] = close.pct_change() * 100
    df["return_4"] = close.pct_change(4) * 100
    df["return_16"] = close.pct_change(16) * 100
    df["return_96"] = close.pct_change(96) * 100

    for period in [20, 50, 200]:
        ema = close.ewm(
            span=period,
            adjust=False,
            min_periods=period,
        ).mean()

        df[f"ema_{period}_distance"] = (
            (close / ema) - 1
        ) * 100

    delta = close.diff()

    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    avg_gain = gains.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14,
    ).mean()

    avg_loss = losses.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14,
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)

    df["rsi_14"] = 100 - (100 / (1 + rs))

    ema_12 = close.ewm(span=12, adjust=False).mean()
    ema_26 = close.ewm(span=26, adjust=False).mean()

    macd = ema_12 - ema_26
    signal = macd.ewm(span=9, adjust=False).mean()

    df["macd"] = macd
    df["macd_signal"] = signal
    df["macd_histogram"] = macd - signal

    previous_close = close.shift(1)

    true_range = pd.concat(
        [
            high - low,
            (high - previous_close).abs(),
            (low - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    df["atr_14_pct"] = (
        true_range.rolling(14).mean() / close
    ) * 100

    df["volatility_20"] = (
        df["return_1"].rolling(20).std()
    )

    df["volatility_96"] = (
        df["return_1"].rolling(96).std()
    )

    typical_price = (high + low + close) / 3

    price_volume = typical_price * volume

    cumulative_pv = price_volume.groupby(
        df["session_date"]
    ).cumsum()

    cumulative_volume = volume.groupby(
        df["session_date"]
    ).cumsum()

    vwap = cumulative_pv / cumulative_volume.replace(
        0, np.nan
    )

    df["vwap_distance"] = (
        (close / vwap) - 1
    ) * 100

    candle_range = high - low

    df["candle_body_pct"] = (
        (close - open_price) / open_price
    ) * 100

    df["candle_range_pct"] = (
        candle_range / open_price
    ) * 100

    df["upper_wick_pct"] = (
        (high - pd.concat([open_price, close], axis=1).max(axis=1))
        / open_price
    ) * 100

    df["lower_wick_pct"] = (
        (pd.concat([open_price, close], axis=1).min(axis=1) - low)
        / open_price
    ) * 100

    previous_open = open_price.shift(1)
    previous_close_candle = close.shift(1)

    df["bullish_engulfing"] = (
        (close > open_price)
        & (previous_close_candle < previous_open)
        & (open_price <= previous_close_candle)
        & (close >= previous_open)
    ).astype(int)

    df["bearish_engulfing"] = (
        (close < open_price)
        & (previous_close_candle > previous_open)
        & (open_price >= previous_close_candle)
        & (close <= previous_open)
    ).astype(int)

    df["distance_from_high_20"] = (
        (close / high.rolling(20).max()) - 1
    ) * 100

    df["distance_from_low_20"] = (
        (close / low.rolling(20).min()) - 1
    ) * 100

    return df


def load_timeframe_features(name, file_path):
    if not file_path.exists():
        raise FileNotFoundError(file_path)

    df = pd.read_parquet(file_path)

    df["candle_close_time_utc"] = pd.to_datetime(
        df["candle_close_time_utc"], utc=True
    )

    df = df[
        df["is_closed"] & df["is_usable"]
    ].copy()

    df = add_technical_indicators(df)

    feature_columns = [
        "return_1",
        "return_4",
        "return_16",
        "return_96",
        "ema_20_distance",
        "ema_50_distance",
        "ema_200_distance",
        "rsi_14",
        "macd",
        "macd_signal",
        "macd_histogram",
        "atr_14_pct",
        "volatility_20",
        "volatility_96",
        "vwap_distance",
        "candle_body_pct",
        "candle_range_pct",
        "upper_wick_pct",
        "lower_wick_pct",
        "bullish_engulfing",
        "bearish_engulfing",
        "distance_from_high_20",
        "distance_from_low_20",
    ]

    df = df.sort_values("candle_close_time_utc").reset_index(
        drop=True
    )

    close_ns = (
        df["candle_close_time_utc"].astype("int64").to_numpy()
        * 1000
    )

    return {
        "name": name,
        "data": df,
        "close_ns": close_ns,
        "feature_columns": feature_columns,
    }


def get_timeframe_snapshot(timeframe, cutoff_ns):
    data = timeframe["data"]
    close_ns = timeframe["close_ns"]

    position = np.searchsorted(
        close_ns,
        cutoff_ns,
        side="right",
    ) - 1

    prefix = timeframe["name"]

    if position < 0:
        return {}

    candle = data.iloc[position]

    result = {}

    for column in timeframe["feature_columns"]:
        value = candle[column]

        result[f"{prefix}_{column}"] = (
            float(value) if pd.notna(value) else np.nan
        )

    result[f"{prefix}_latest_candle_close_utc"] = (
        candle["candle_close_time_utc"]
    )

    return result


def prepare_session_history(sessions):
    history = sessions[
        sessions["is_closed"] & sessions["is_usable"]
    ].copy()

    history = history.sort_values(
        "session_end_time_utc"
    ).reset_index(drop=True)

    history["session_end_ns"] = (
        history["session_end_time_utc"].astype("int64") * 1000
    )

    same_session_history = {}

    for name, group in history.groupby("session_name"):
        group = group.sort_values(
            "session_end_time_utc"
        ).reset_index(drop=True)

        same_session_history[name] = {
            "data": group,
            "end_ns": group["session_end_ns"].to_numpy(),
        }

    daily = (
        history.groupby("session_date")
        .agg(
            session_count=("session_name", "nunique"),
            open=("open", "first"),
            high=("high", "max"),
            low=("low", "min"),
            close=("close", "last"),
        )
        .reset_index()
        .sort_values("session_date")
    )

    daily = daily[daily["session_count"] == 3].reset_index(
        drop=True
    )

    daily["date_ns"] = (
        pd.to_datetime(daily["session_date"]).astype("int64") * 1000
    )

    return history, same_session_history, daily


def add_previous_session_features(
    row,
    target,
    history,
    same_session_history,
    daily,
):
    cutoff_ns = pd.Timestamp(
        target["session_start_time_utc"]
    ).value

    previous_position = np.searchsorted(
        history["session_end_ns"].to_numpy(),
        cutoff_ns,
        side="right",
    ) - 1

    if previous_position >= 0:
        previous = history.iloc[previous_position]

        row["previous_session_return_pct"] = previous["return_pct"]
        row["previous_session_range_pct"] = previous["range_pct"]
        row["previous_session_volume"] = previous["volume"]

        row["previous_session_id"] = SESSION_IDS.get(
            previous["session_name"], -1
        )

    same = same_session_history[target["session_name"]]

    same_position = np.searchsorted(
        same["end_ns"],
        cutoff_ns,
        side="right",
    ) - 1

    if same_position >= 0:
        previous_same = same["data"].iloc[same_position]

        row["previous_same_session_return_pct"] = (
            previous_same["return_pct"]
        )

        row["previous_same_session_range_pct"] = (
            previous_same["range_pct"]
        )

    current_date = pd.Timestamp(
        target["session_date"]
    ).normalize()

    date_ns = current_date.value

    daily_position = np.searchsorted(
        daily["date_ns"].to_numpy(),
        date_ns,
        side="left",
    ) - 1

    if daily_position >= 0:
        previous_day = daily.iloc[daily_position]

        row["previous_day_open"] = previous_day["open"]
        row["previous_day_high"] = previous_day["high"]
        row["previous_day_low"] = previous_day["low"]
        row["previous_day_close"] = previous_day["close"]

        reference_price = previous_day["close"]

        row["distance_from_previous_day_high_pct"] = (
            reference_price / previous_day["high"] - 1
        ) * 100

        row["distance_from_previous_day_low_pct"] = (
            reference_price / previous_day["low"] - 1
        ) * 100

        row["previous_day_range_pct"] = (
            (previous_day["high"] - previous_day["low"])
            / reference_price
        ) * 100


def build_features():
    if not SESSION_FILE.exists():
        raise FileNotFoundError(SESSION_FILE)

    sessions = pd.read_parquet(SESSION_FILE)

    for column in [
        "session_start_time_utc",
        "session_end_time_utc",
    ]:
        sessions[column] = pd.to_datetime(
            sessions[column], utc=True
        )

    sessions["session_date"] = pd.to_datetime(
        sessions["session_date"]
    )

    print("Loading and calculating timeframe indicators...")

    timeframes = []

    for name, file_path in TIMEFRAME_FILES.items():
        timeframe = load_timeframe_features(name, file_path)
        timeframes.append(timeframe)

        print(
            f"{name}: {len(timeframe['data']):,} usable candles"
        )

    history, same_history, daily = prepare_session_history(
        sessions
    )

    results = []

    sessions = sessions.sort_values(
        "session_start_time_utc"
    ).reset_index(drop=True)

    print("\nBuilding session feature snapshots...")

    for index, target in sessions.iterrows():
        cutoff_ns = pd.Timestamp(
            target["session_start_time_utc"]
        ).value

        row = {
            "session_date": target["session_date"],
            "session_name": target["session_name"],
            "session_id": SESSION_IDS[target["session_name"]],
            "session_start_time_utc": target["session_start_time_utc"],
            "session_end_time_utc": target["session_end_time_utc"],
            "target_class": target["target_class"],
            "target_encoded": target["target_encoded"],
            "target_ready": target["target_ready"],
            "is_usable": target["is_usable"],
        }

        for timeframe in timeframes:
            row.update(
                get_timeframe_snapshot(timeframe, cutoff_ns)
            )

        add_previous_session_features(
            row,
            target,
            history,
            same_history,
            daily,
        )

        results.append(row)

        if (index + 1) % 1000 == 0:
            print(
                f"Processed {index + 1:,}/{len(sessions):,} sessions"
            )

    features = pd.DataFrame(results)

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    features.to_parquet(
        OUTPUT_FILE,
        index=False,
        compression="snappy",
    )

    numeric_features = features.select_dtypes(
        include="number"
    ).columns.tolist()

    print("\nFeature dataset created")
    print(f"Output: {OUTPUT_FILE}")
    print(f"Total records: {len(features):,}")
    print(f"Target-ready records: {features['target_ready'].sum():,}")
    print(f"Numeric columns: {len(numeric_features)}")
    print(f"Total columns: {len(features.columns)}")

    print("\nRecords by session:")
    print(features.groupby("session_name").size())

    print("\nMissing feature values:")
    feature_columns = [
        column for column in numeric_features
        if column not in [
            "session_id",
            "target_encoded",
        ]
    ]

    print(
        features[feature_columns]
        .isna()
        .sum()
        .sort_values(ascending=False)
        .head(20)
    )

    print("\nLatest feature records:")
    print(
        features[
            [
                "session_date",
                "session_name",
                "session_id",
                "15m_rsi_14",
                "1h_rsi_14",
                "4h_rsi_14",
                "15m_vwap_distance",
                "previous_session_return_pct",
                "target_class",
            ]
        ].tail(6).to_string(index=False)
    )


if __name__ == "__main__":
    build_features()
