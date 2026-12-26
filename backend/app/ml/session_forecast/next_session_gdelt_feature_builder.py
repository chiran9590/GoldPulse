
import json
from pathlib import Path

import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[3]

DATA_DIR = BASE_DIR / "data/session_forecast"
GDELT_DIR = DATA_DIR / "external/processed/gdelt"
PROCESSED_DIR = DATA_DIR / "processed"

PROGRESS_FILE = GDELT_DIR / "download_progress.json"

SNAPSHOT_FILE = (
    PROCESSED_DIR / "xauusd_next_session_snapshots_technical.parquet"
)

OUTPUT_FILE = (
    PROCESSED_DIR / "xauusd_next_session_snapshots_gdelt.parquet"
)

COLLECTION_START = pd.Timestamp("2013-04-01", tz="UTC")
DAY_NS = pd.Timedelta(days=1).value

WINDOWS = [1, 3, 7, 30]

COUNT_COLUMNS = [
    "event_count",
    "quad_1_count",
    "quad_2_count",
    "quad_3_count",
    "quad_4_count",
    *[f"root_{i:02d}_count" for i in range(1, 21)],
]


def load_gdelt_data():
    files = sorted(GDELT_DIR.glob("gdelt_daily_*.parquet"))

    if not files:
        raise FileNotFoundError("No GDELT daily Parquet files found.")

    print(f"Loading {len(files):,} daily GDELT files...", flush=True)

    data = pd.concat(
        [pd.read_parquet(path) for path in files],
        ignore_index=True,
    )

    data["date_added"] = pd.to_datetime(
        data["date_added"],
        utc=True,
    ).dt.normalize()

    if data["date_added"].duplicated().any():
        raise ValueError("Duplicate GDELT archive dates found.")

    data = data.sort_values("date_added").reset_index(drop=True)

    for column in COUNT_COLUMNS:
        if column not in data.columns:
            raise ValueError(f"Missing GDELT column: {column}")

        data[column] = pd.to_numeric(
            data[column],
            errors="coerce",
        ).fillna(0)

    for column in ["goldstein_mean", "goldstein_sum", "tone_mean"]:
        data[column] = pd.to_numeric(
            data[column],
            errors="coerce",
        )

    goldstein_count_available = (
        data["goldstein_count"].notna()
        if "goldstein_count" in data.columns
        else pd.Series(False, index=data.index)
    )

    data["goldstein_count"] = pd.to_numeric(
        data.get("goldstein_count", data["event_count"]),
        errors="coerce",
    ).fillna(data["event_count"])

    data["tone_count"] = pd.to_numeric(
        data.get("tone_count", data["event_count"]),
        errors="coerce",
    ).fillna(data["event_count"])

    data["goldstein_weighted_sum"] = (
        data["goldstein_sum"].fillna(0).where(
            goldstein_count_available,
            data["goldstein_mean"].fillna(0) * data["event_count"],
        )
    )

    data["tone_sum"] = (
        data["tone_mean"].fillna(0) * data["tone_count"]
    )

    data["available_at_utc"] = (
        data["date_added"] + pd.Timedelta(days=1)
    )

    return data


def load_unavailable_dates():
    if not PROGRESS_FILE.exists():
        raise FileNotFoundError(PROGRESS_FILE)

    progress = json.loads(PROGRESS_FILE.read_text())

    dates = pd.to_datetime(
        progress.get("unavailable_dates", []),
        format="%Y%m%d",
        utc=True,
    )

    return pd.DatetimeIndex(dates).normalize().unique().sort_values()


def build_prefix_sums(data):
    columns = [
        "event_count",
        "goldstein_count",
        "tone_count",
        "goldstein_weighted_sum",
        "tone_sum",
        *COUNT_COLUMNS[1:],
    ]

    prefix = {}

    for column in columns:
        values = data[column].to_numpy(dtype=np.float64)
        prefix[column] = np.concatenate(
            ([0.0], np.cumsum(values))
        )

    return prefix


def add_window_features(
    features,
    snapshots_ns,
    available_ns,
    unavailable_ns,
    prefix,
    window,
):
    window_start_ns = snapshots_ns - window * DAY_NS

    start_indices = np.searchsorted(
        available_ns,
        window_start_ns,
        side="right",
    )

    end_indices = np.searchsorted(
        available_ns,
        snapshots_ns,
        side="right",
    )

    archive_count = end_indices - start_indices

    start_day_ns = (
        (window_start_ns // DAY_NS) * DAY_NS + DAY_NS
    )

    collection_start_ns = COLLECTION_START.value + DAY_NS

    start_day_ns = np.maximum(
        start_day_ns,
        collection_start_ns,
    )

    end_day_ns = (
        snapshots_ns // DAY_NS
    ) * DAY_NS

    expected_count = np.maximum(
        0,
        ((end_day_ns - start_day_ns) // DAY_NS) + 1,
    )

    unavailable_start = np.searchsorted(
        unavailable_ns,
        start_day_ns,
        side="left",
    )

    unavailable_end = np.searchsorted(
        unavailable_ns,
        end_day_ns,
        side="right",
    )

    unavailable_count = np.where(
        expected_count > 0,
        unavailable_end - unavailable_start,
        0,
    )

    missing_count = np.maximum(
        0,
        expected_count - archive_count,
    )

    features[f"gdelt_{window}d_archive_count"] = archive_count
    features[f"gdelt_{window}d_missing_count"] = missing_count
    features[f"gdelt_{window}d_unavailable_count"] = unavailable_count

    features[f"gdelt_{window}d_coverage_ratio"] = np.divide(
        archive_count,
        expected_count,
        out=np.full(len(snapshots_ns), np.nan),
        where=expected_count > 0,
    )

    features[f"gdelt_{window}d_coverage_complete"] = (
        (expected_count > 0) & (missing_count == 0)
    ).astype(np.int8)

    def window_sum(column):
        return (
            prefix[column][end_indices]
            - prefix[column][start_indices]
        )

    event_count = window_sum("event_count")

    features[f"gdelt_{window}d_event_count"] = np.where(
        expected_count > 0,
        event_count,
        np.nan,
    )

    features[f"gdelt_{window}d_log_event_count"] = np.where(
        expected_count > 0,
        np.log1p(event_count),
        np.nan,
    )

    goldstein_count = window_sum("goldstein_count")
    tone_count = window_sum("tone_count")

    goldstein_mean = np.divide(
        window_sum("goldstein_weighted_sum"),
        goldstein_count,
        out=np.full(len(snapshots_ns), np.nan),
        where=goldstein_count > 0,
    )

    tone_mean = np.divide(
        window_sum("tone_sum"),
        tone_count,
        out=np.full(len(snapshots_ns), np.nan),
        where=tone_count > 0,
    )

    features[f"gdelt_{window}d_goldstein_mean"] = np.where(
        expected_count > 0,
        goldstein_mean,
        np.nan,
    )

    features[f"gdelt_{window}d_tone_mean"] = np.where(
        expected_count > 0,
        tone_mean,
        np.nan,
    )

    for column in COUNT_COLUMNS[1:]:
        features[f"gdelt_{window}d_{column}"] = np.where(
            expected_count > 0,
            window_sum(column),
            np.nan,
        )


def build_features():
    if not SNAPSHOT_FILE.exists():
        raise FileNotFoundError(SNAPSHOT_FILE)

    print("Loading snapshot timestamps...", flush=True)

    snapshots = pd.read_parquet(
        SNAPSHOT_FILE,
        columns=["snapshot_time_utc"],
    )

    snapshots["snapshot_time_utc"] = pd.to_datetime(
        snapshots["snapshot_time_utc"],
        utc=True,
    )

    if snapshots["snapshot_time_utc"].duplicated().any():
        raise ValueError("Duplicate snapshot timestamps found.")

    snapshots = snapshots.sort_values(
        "snapshot_time_utc"
    ).reset_index(drop=True)

    snapshots_ns = (
        snapshots["snapshot_time_utc"]
        .dt.as_unit("ns")
        .astype("int64")
        .to_numpy()
    )

    print(f"Snapshots: {len(snapshots):,}")

    print("\nLoading GDELT archives...", flush=True)

    gdelt = load_gdelt_data()
    unavailable_dates = load_unavailable_dates()

    available_ns = (
        gdelt["available_at_utc"]
        .dt.as_unit("ns")
        .astype("int64")
        .to_numpy()
    )

    unavailable_ns = (
        unavailable_dates.as_unit("ns").asi8 + DAY_NS
    )

    prefix = build_prefix_sums(gdelt)

    print("GDELT archive records:", len(gdelt))
    print("Unavailable archive dates:", len(unavailable_dates))

    features = {}

    collection_available_ns = (
        COLLECTION_START.value + DAY_NS
    )

    features["gdelt_coverage_available"] = (
        snapshots_ns >= collection_available_ns
    ).astype(np.int8)

    for window in WINDOWS:
        print(f"Building {window}-day features...", flush=True)

        add_window_features(
            features,
            snapshots_ns,
            available_ns,
            unavailable_ns,
            prefix,
            window,
        )

    end_indices = np.searchsorted(
        available_ns,
        snapshots_ns,
        side="right",
    )

    latest_available_ns = np.full(
        len(snapshots_ns),
        np.nan,
    )

    valid = end_indices > 0

    latest_available_ns[valid] = available_ns[
        end_indices[valid] - 1
    ]

    features["gdelt_archive_feed_lag_days"] = (
        snapshots_ns - latest_available_ns
    ) / DAY_NS

    features["gdelt_archive_feed_lag_days"] = np.where(
        features["gdelt_coverage_available"] == 1,
        features["gdelt_archive_feed_lag_days"],
        np.nan,
    )

    result = pd.DataFrame(features)

    result.insert(
        0,
        "snapshot_time_utc",
        snapshots["snapshot_time_utc"],
    )

    print("\nRunning validation checks...", flush=True)

    if result["snapshot_time_utc"].duplicated().any():
        raise ValueError("Duplicate output snapshot timestamps.")

    if len(result) != len(snapshots):
        raise ValueError("Snapshot row count changed.")

    pre_coverage = (
        result["gdelt_coverage_available"] == 0
    )

    if not (
        result.loc[pre_coverage, "gdelt_1d_event_count"].isna()
    ).all():
        raise ValueError(
            "Pre-coverage GDELT values must remain unavailable."
        )

    if not (
        result["gdelt_coverage_available"].isin([0, 1]).all()
    ):
        raise ValueError("Invalid GDELT coverage indicator.")

    print("Snapshot timestamps validated.")
    print("Pre-2013 GDELT coverage handling validated.")

    return result


def main():
    result = build_features()

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    result.to_parquet(
        OUTPUT_FILE,
        index=False,
        compression="snappy",
    )

    print("\nNext-session GDELT dataset created.")
    print("Output:", OUTPUT_FILE)
    print("Rows:", f"{len(result):,}")
    print("Columns:", len(result.columns))

    print("\nCoverage distribution:")
    print(
        result["gdelt_coverage_available"]
        .value_counts(dropna=False)
        .to_string()
    )

    print("\nLatest GDELT features:")
    columns = [
        "snapshot_time_utc",
        "gdelt_coverage_available",
        "gdelt_1d_event_count",
        "gdelt_1d_goldstein_mean",
        "gdelt_1d_tone_mean",
        "gdelt_7d_event_count",
        "gdelt_7d_coverage_ratio",
        "gdelt_30d_event_count",
        "gdelt_archive_feed_lag_days",
    ]

    print(
        result[columns].tail(5).to_string(index=False)
    )


if __name__ == "__main__":
    main()
