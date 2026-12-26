from pathlib import Path

import numpy as np
import pandas as pd


DATA_DIR = Path("data/session_forecast")
PROCESSED_DIR = DATA_DIR / "processed"
FRED_DIR = DATA_DIR / "external/raw/fred"

TECHNICAL_FILE = (
    PROCESSED_DIR / "xauusd_next_session_snapshots_technical.parquet"
)

DXY_FILE = DATA_DIR / "external/raw/market/dxy_daily.parquet"

OUTPUT_FILE = (
    PROCESSED_DIR / "xauusd_next_session_snapshots_economic.parquet"
)

FRED_FILES = {
    "fed_funds_monthly": "fedfunds_initial_releases.parquet",
    "fed_funds_daily": "dff_initial_releases.parquet",
    "cpi": "cpiaucsl_initial_releases.parquet",
    "unemployment": "unrate_initial_releases.parquet",
    "payrolls": "payems_initial_releases.parquet",
    "yield_2y": "dgs2_initial_releases.parquet",
    "yield_10y": "dgs10_initial_releases.parquet",
    "vix": "vixcls_initial_releases.parquet",
}

NY_TIMEZONE = "America/New_York"


def load_release_data(name, filename):
    path = FRED_DIR / filename

    if not path.exists():
        raise FileNotFoundError(path)

    df = pd.read_parquet(path).copy()

    required = [
        "value",
        "observation_date",
        "available_date",
    ]

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(
            f"{name} is missing columns: {sorted(missing)}"
        )

    df["value"] = pd.to_numeric(
        df["value"],
        errors="coerce",
    )

    df["observation_date"] = pd.to_datetime(
        df["observation_date"]
    ).dt.normalize()

    df["available_date"] = pd.to_datetime(
        df["available_date"]
    ).dt.normalize()

    df = df.dropna(
        subset=["value", "observation_date", "available_date"]
    )

    available_local = (
        df["available_date"] + pd.Timedelta(days=1)
    ).dt.tz_localize(NY_TIMEZONE)

    df["available_at_utc"] = (
        available_local.dt.tz_convert("UTC")
    )

    df = df.sort_values(
        ["available_at_utc", "observation_date"]
    ).reset_index(drop=True)

    if df.empty:
        raise ValueError(f"No valid records found for {name}.")

    return df


def prepare_fred_features(name, df):
    data = df.copy()

    data = data.sort_values(
        "observation_date"
    ).reset_index(drop=True)

    feature = pd.DataFrame({
        "available_at_utc": data["available_at_utc"],
        f"{name}_observation_date": data["observation_date"],
        f"{name}_value": data["value"],
    })

    if name == "cpi":
        previous_year = data["value"].shift(12)

        feature["cpi_yoy_pct"] = (
            data["value"] / previous_year - 1
        ) * 100

    elif name == "payrolls":
        previous = data["value"].shift(1)

        feature["payrolls_monthly_change"] = (
            data["value"] - previous
        )

        feature["payrolls_monthly_change_pct"] = (
            data["value"] / previous - 1
        ) * 100

    elif name in ["yield_2y", "yield_10y", "vix"]:
        feature[f"{name}_change_5"] = (
            data["value"] - data["value"].shift(5)
        )

    return feature.sort_values(
        "available_at_utc"
    ).reset_index(drop=True)


def load_dxy():
    if not DXY_FILE.exists():
        raise FileNotFoundError(DXY_FILE)

    df = pd.read_parquet(DXY_FILE).copy()

    df["observation_date"] = pd.to_datetime(
        df["observation_date"]
    ).dt.normalize()

    df["available_date"] = pd.to_datetime(
        df["available_date"]
    ).dt.normalize()

    df["close"] = pd.to_numeric(
        df["close"],
        errors="coerce",
    )

    df = df.dropna(
        subset=["observation_date", "available_date", "close"]
    )

    df = df.sort_values(
        "observation_date"
    ).reset_index(drop=True)

    available_local = (
        df["available_date"] + pd.Timedelta(days=1)
    ).dt.tz_localize(NY_TIMEZONE)

    df["available_at_utc"] = (
        available_local.dt.tz_convert("UTC")
    )

    for period in [1, 5, 20]:
        df[f"dxy_return_{period}"] = (
            df["close"].pct_change(period) * 100
        )

    return df.sort_values(
        "available_at_utc"
    ).reset_index(drop=True)


def prepare_dxy_features(df):
    return pd.DataFrame({
        "available_at_utc": df["available_at_utc"],
        "dxy_observation_date": df["observation_date"],
        "dxy_close": df["close"],
        "dxy_return_1": df["dxy_return_1"],
        "dxy_return_5": df["dxy_return_5"],
        "dxy_return_20": df["dxy_return_20"],
    }).sort_values(
        "available_at_utc"
    ).reset_index(drop=True)


def add_age_feature(df, observation_column, age_column):
    observation = pd.to_datetime(
        df[observation_column],
        errors="coerce",
    )

    snapshot = pd.to_datetime(
        df["snapshot_time_utc"],
        utc=True,
    ).dt.tz_localize(None).dt.normalize()

    df[age_column] = (
        snapshot - observation.dt.normalize()
    ).dt.total_seconds() / 86400

    return df


def merge_asof_features(snapshots, features, prefix):
    available_column = f"{prefix}_available_at_utc"

    features = features.rename(
        columns={
            "available_at_utc": available_column,
        }
    )

    snapshots = pd.merge_asof(
        snapshots.sort_values("snapshot_time_utc"),
        features.sort_values(available_column),
        left_on="snapshot_time_utc",
        right_on=available_column,
        direction="backward",
        allow_exact_matches=True,
    )

    if (
        snapshots[available_column].dropna()
        > snapshots.loc[
            snapshots[available_column].notna(),
            "snapshot_time_utc",
        ]
    ).any():
        raise ValueError(
            f"Future availability detected in {prefix}."
        )

    return snapshots


def build_features():
    if not TECHNICAL_FILE.exists():
        raise FileNotFoundError(TECHNICAL_FILE)

    print("Loading technical snapshots...")

    snapshots = pd.read_parquet(
        TECHNICAL_FILE
    ).copy()

    snapshots["snapshot_time_utc"] = pd.to_datetime(
        snapshots["snapshot_time_utc"],
        utc=True,
    )

    snapshots = snapshots.sort_values(
        "snapshot_time_utc"
    ).reset_index(drop=True)

    print(f"Technical snapshots: {len(snapshots):,}")

    print("\nLoading FRED release datasets...")

    datasets = {}

    for name, filename in FRED_FILES.items():
        raw = load_release_data(name, filename)

        features = prepare_fred_features(
            name,
            raw,
        )

        datasets[name] = features

        print(
            f"{name}: {len(raw):,} observations"
        )

    print("\nMerging point-in-time FRED features...")

    for name, features in datasets.items():
        snapshots = merge_asof_features(
            snapshots,
            features,
            name,
        )

    print("\nLoading DXY data...")

    dxy_raw = load_dxy()
    dxy_features = prepare_dxy_features(dxy_raw)

    print(f"DXY observations: {len(dxy_raw):,}")

    snapshots = merge_asof_features(
        snapshots,
        dxy_features,
        "dxy",
    )

    print("\nCalculating economic feature ages...")

    age_sources = {
        "fed_funds_monthly": "fed_funds_monthly_observation_date",
        "fed_funds_daily": "fed_funds_daily_observation_date",
        "cpi": "cpi_observation_date",
        "unemployment": "unemployment_observation_date",
        "payrolls": "payrolls_observation_date",
        "yield_2y": "yield_2y_observation_date",
        "yield_10y": "yield_10y_observation_date",
        "vix": "vix_observation_date",
        "dxy": "dxy_observation_date",
    }

    for name, observation_column in age_sources.items():
        age_column = f"{name}_age_days"

        snapshots = add_age_feature(
            snapshots,
            observation_column,
            age_column,
        )

    snapshots["yield_spread_10y_2y"] = (
        snapshots["yield_10y_value"]
        - snapshots["yield_2y_value"]
    )

    print("\nRunning availability checks...")

    availability_columns = [
        column
        for column in snapshots.columns
        if column.endswith("_available_at_utc")
    ]

    for column in availability_columns:
        valid = snapshots[column].notna()

        if not (
            snapshots.loc[valid, column]
            <= snapshots.loc[valid, "snapshot_time_utc"]
        ).all():
            raise ValueError(
                f"Availability leakage detected: {column}"
            )

    print("All economic availability timestamps are valid.")

    return snapshots


def main():
    snapshots = build_features()

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    snapshots.to_parquet(
        OUTPUT_FILE,
        index=False,
        compression="snappy",
    )

    print("\nEconomic dataset created.")
    print(f"Output: {OUTPUT_FILE}")
    print(f"Rows: {len(snapshots):,}")
    print(f"Columns: {len(snapshots.columns):,}")

    print("\nLatest economic features:")

    columns = [
        "snapshot_time_utc",
        "fed_funds_monthly_value",
        "fed_funds_daily_value",
        "cpi_value",
        "cpi_yoy_pct",
        "unemployment_value",
        "payrolls_monthly_change_pct",
        "yield_2y_value",
        "yield_10y_value",
        "yield_spread_10y_2y",
        "vix_value",
        "dxy_close",
        "dxy_return_5",
    ]

    print(
        snapshots[columns]
        .tail(5)
        .to_string(index=False)
    )

    print("\nMissing economic values:")

    economic_columns = [
        column
        for column in snapshots.columns
        if any(
            column.startswith(prefix)
            for prefix in [
                "fed_funds_",
                "cpi_",
                "unemployment_",
                "payrolls_",
                "yield_",
                "vix_",
                "dxy_",
            ]
        )
    ]

    print(
        snapshots[economic_columns]
        .isna()
        .sum()
        .sort_values(ascending=False)
        .head(25)
    )


if __name__ == "__main__":
    main()
