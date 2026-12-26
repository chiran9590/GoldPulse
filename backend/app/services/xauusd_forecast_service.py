import json
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from app.ml.session_forecast.feature_engineering import (
    TIMEFRAME_FILES,
    load_timeframe_features,
)
from app.ml.session_forecast.session_builder import get_session_times
from app.ml.session_forecast.next_session_external_feature_builder import (
    FRED_FILES,
    load_release_data,
    prepare_fred_features,
    load_dxy,
    prepare_dxy_features,
    add_age_feature,
    merge_asof_features,
)
from app.ml.session_forecast.next_session_gdelt_feature_builder import (
    COLLECTION_START,
    DAY_NS,
    WINDOWS,
    load_gdelt_data,
    load_unavailable_dates,
    build_prefix_sums,
    add_window_features,
)

BASE_DIR = Path(__file__).resolve().parents[2]
ARTIFACT_DIR = BASE_DIR / "data/session_forecast/final_holdout/artifacts"

MODEL_CONFIGS = {
    "asia_to_london_specific": {
        "transition": "Asia to London",
        "input_session": "Asia",
        "target_session": "London",
        "timeframe": "1h",
    },
    "london_to_new_york_4h_challenger": {
        "transition": "London to New York",
        "input_session": "London",
        "target_session": "New York",
        "timeframe": "4h",
    },
    "new_york_to_asia_specific": {
        "transition": "New York to Asia",
        "input_session": "New York",
        "target_session": "Asia",
        "timeframe": "1h",
    },
}

CLASS_MAPPING = {
    0: "Bearish",
    1: "Bullish",
    2: "Sideways",
}

AGE_FEATURES = {
    "fed_funds_monthly": (
        "fed_funds_monthly_observation_date",
        "fed_funds_monthly_age_days",
    ),
    "fed_funds_daily": (
        "fed_funds_daily_observation_date",
        "fed_funds_daily_age_days",
    ),
    "cpi": ("cpi_observation_date", "cpi_age_days"),
    "unemployment": (
        "unemployment_observation_date",
        "unemployment_age_days",
    ),
    "payrolls": ("payrolls_observation_date", "payrolls_age_days"),
    "yield_2y": ("yield_2y_observation_date", "yield_2y_age_days"),
    "yield_10y": ("yield_10y_observation_date", "yield_10y_age_days"),
    "vix": ("vix_observation_date", "vix_age_days"),
    "dxy": ("dxy_observation_date", "dxy_age_days"),
}


@lru_cache(maxsize=1)
def get_gdelt_cache():
    data = load_gdelt_data()
    unavailable = load_unavailable_dates()

    available_ns = (
        data["available_at_utc"]
        .dt.as_unit("ns")
        .astype("int64")
        .to_numpy()
    )
    unavailable_ns = unavailable.as_unit("ns").asi8 + DAY_NS
    prefix = build_prefix_sums(data)

    return available_ns, unavailable_ns, prefix


@lru_cache(maxsize=1)
def get_model_bundle(name):
    folder = ARTIFACT_DIR / name
    metadata = json.loads((folder / "metadata.json").read_text())
    model = joblib.load(folder / "model.joblib")
    preprocessor = joblib.load(folder / "preprocessor.joblib")

    expected = list(preprocessor.feature_names_in_)
    if expected != metadata["features"]:
        raise ValueError(f"{name}: metadata and preprocessor features differ")

    if list(model.classes_) != [0, 1, 2]:
        raise ValueError(f"{name}: unexpected model class order")

    return metadata, model, preprocessor, expected


def get_session_from_timestamp(timestamp):
    local = timestamp.tz_convert("America/New_York")
    hour = local.hour
    date = local.date()

    if hour >= 18:
        return "Asia", date + timedelta(days=1)
    if hour < 3:
        return "Asia", date
    if hour < 8:
        return "London", date
    if hour < 17:
        return "New York", date
    return "New York", date


def get_target_session_date(input_session, input_date):
    if input_session == "New York":
        return input_date + timedelta(days=1)
    return input_date


def get_market_status(now):
    local = now.astimezone(
        timezone.utc
    ).astimezone(
        __import__("zoneinfo").ZoneInfo("America/New_York")
    )

    if local.weekday() == 5:
        return "closed"
    if local.weekday() == 6 and local.hour < 17:
        return "closed"
    if local.weekday() == 4 and local.hour >= 17:
        return "closed"
    if local.hour >= 17 and local.hour < 18:
        return "closed"

    return "open"


def get_latest_snapshot(now):
    timeframe = load_timeframe_features(
        "15m",
        TIMEFRAME_FILES["15m"],
    )
    data = timeframe["data"]

    eligible = data.loc[
        data["candle_close_time_utc"] <= pd.Timestamp(now)
    ]

    if eligible.empty:
        raise ValueError("No completed usable 15m candle is available")

    candle = eligible.iloc[-1]
    snapshot_time = candle["candle_close_time_utc"]

    return snapshot_time, candle


def build_technical_features(snapshot_time):
    cutoff = pd.Timestamp(snapshot_time)
    result = {}

    for name in ["15m", "1h", "4h"]:
        timeframe = load_timeframe_features(
            name,
            TIMEFRAME_FILES[name],
        )
        data = timeframe["data"]

        eligible = data.loc[
            data["candle_close_time_utc"] <= cutoff
        ]

        if eligible.empty:
            continue

        candle = eligible.iloc[-1]

        for column in timeframe["feature_columns"]:
            value = candle[column]
            result[f"{name}_{column}"] = (
                float(value) if pd.notna(value) else np.nan
            )

        result[f"{name}_latest_candle_close_utc"] = (
            candle["candle_close_time_utc"]
        )

    return result


def build_economic_features(snapshot_time):
    snapshots = pd.DataFrame({
        "snapshot_time_utc": [pd.Timestamp(snapshot_time)]
    })

    for name, filename in FRED_FILES.items():
        raw = load_release_data(name, filename)
        features = prepare_fred_features(name, raw)
        snapshots = merge_asof_features(
            snapshots,
            features,
            name,
        )

    dxy = prepare_dxy_features(load_dxy())
    snapshots = merge_asof_features(
        snapshots,
        dxy,
        "dxy",
    )

    for observation_column, age_column in AGE_FEATURES.values():
        snapshots = add_age_feature(
            snapshots,
            observation_column,
            age_column,
        )

    snapshots["yield_spread_10y_2y"] = (
        snapshots["yield_10y_value"]
        - snapshots["yield_2y_value"]
    )

    return snapshots.iloc[0].to_dict()


def build_gdelt_features(snapshot_time):
    snapshot_ns = np.array(
        [pd.Timestamp(snapshot_time).value],
        dtype=np.int64,
    )

    available_ns, unavailable_ns, prefix = get_gdelt_cache()

    features = {
        "gdelt_coverage_available": (
            snapshot_ns >= COLLECTION_START.value + DAY_NS
        ).astype(np.int8)
    }

    for window in WINDOWS:
        add_window_features(
            features,
            snapshot_ns,
            available_ns,
            unavailable_ns,
            prefix,
            window,
        )

    end_indices = np.searchsorted(
        available_ns,
        snapshot_ns,
        side="right",
    )

    latest_available = np.full(1, np.nan)
    if end_indices[0] > 0:
        latest_available[0] = available_ns[end_indices[0] - 1]

    lag = (snapshot_ns - latest_available) / DAY_NS
    features["gdelt_archive_feed_lag_days"] = np.where(
        features["gdelt_coverage_available"] == 1,
        lag,
        np.nan,
    )

    result = {key: value[0] for key, value in features.items()}

    for window in WINDOWS:
        prefix_name = f"gdelt_{window}d"
        zero_events = (
            result["gdelt_coverage_available"] == 1
            and result.get(f"{prefix_name}_event_count", np.nan) == 0
        )
        result[f"{prefix_name}_zero_events"] = int(zero_events)

        if zero_events:
            result[f"{prefix_name}_goldstein_mean"] = 0.0
            result[f"{prefix_name}_tone_mean"] = 0.0

    return result


def build_model_features(model_name, snapshot_time, input_session):
    metadata, model, preprocessor, expected = get_model_bundle(model_name)

    row = {
        **build_technical_features(snapshot_time),
        "input_session_name": input_session,
    }

    if metadata["timeframe"] == "1h":
        row.update(build_economic_features(snapshot_time))
        row.update(build_gdelt_features(snapshot_time))

    for column in expected:
        if column.endswith("__missing"):
            source = column.removesuffix("__missing")
            row[column] = int(pd.isna(row.get(source, np.nan)))

    missing = [
        column for column in expected
        if column not in row
    ]
    if missing:
        raise ValueError(
            f"{model_name}: missing model inputs: {missing}"
        )

    features = pd.DataFrame(
        [[row[column] for column in expected]],
        columns=expected,
    )

    transformed = preprocessor.transform(features)
    prediction = int(model.predict(transformed)[0])
    probabilities = model.predict_proba(transformed)[0]

    probability_map = {
        CLASS_MAPPING[int(class_id)]: round(
            float(probability) * 100,
            2,
        )
        for class_id, probability in zip(
            model.classes_,
            probabilities,
        )
    }

    return {
        "model": metadata.get("model", model_name),
        "transition": MODEL_CONFIGS[model_name]["transition"],
        "timeframe": metadata["timeframe"],
        "prediction": CLASS_MAPPING[prediction],
        "probabilities": probability_map,
        "feature_count": len(expected),
        "probabilities_are_calibrated": False,
        "validation": {
            "accuracy": metadata.get("test_accuracy"),
            "balanced_accuracy": metadata.get("test_balanced_accuracy"),
            "macro_f1": metadata.get("test_macro_f1"),
        },
        "latest_candle_close_utc": str(
            row.get(
                f'{metadata["timeframe"]}_latest_candle_close_utc'
            )
        ),
    }


def get_xauusd_forecast():
    now = datetime.now(timezone.utc)
    snapshot_time, latest_candle = get_latest_snapshot(now)

    input_session, input_date = get_session_from_timestamp(
        snapshot_time
    )

    target_date = get_target_session_date(
        input_session,
        input_date,
    )

    target_session = {
        "Asia": "London",
        "London": "New York",
        "New York": "Asia",
    }[input_session]

    input_start, input_end, _, _ = get_session_times(
        input_date,
        input_session,
    )
    target_start, target_end, _, _ = get_session_times(
        target_date,
        target_session,
    )

    market_status = get_market_status(now)
    age_minutes = (
        pd.Timestamp(now) - pd.Timestamp(snapshot_time)
    ).total_seconds() / 60

    is_stale = market_status == "closed" or age_minutes > 45
    target_has_elapsed = pd.Timestamp(now) >= pd.Timestamp(target_end)
    forecast_validity = (
        "expired" if target_has_elapsed
        else "in_progress" if pd.Timestamp(now) >= pd.Timestamp(target_start)
        else "upcoming"
    )

    forecasts = {}
    for name, config in MODEL_CONFIGS.items():
        if config["input_session"] != input_session:
            continue

        forecasts[name] = build_model_features(
            name,
            snapshot_time,
            input_session,
        )

    if not forecasts:
        raise ValueError(
            f"No selected transition model for input session {input_session}"
        )

    return {
        "symbol": "XAUUSD",
        "forecast_type": "next_session",
        "status": "experimental",
        "forecast_validity": forecast_validity,
        "market_status": market_status,
        "data_status": "stale" if is_stale else "fresh",
        "is_stale": is_stale,
        "stale_reason": (
            "Market is closed or latest completed candle is outdated."
            if is_stale else None
        ),
        "input_session": {
            "name": input_session,
            "date": str(input_date),
            "start_utc": input_start.isoformat(),
            "end_utc": input_end.isoformat(),
        },
        "target_session": {
            "name": target_session,
            "date": str(target_date),
            "start_utc": target_start.isoformat(),
            "end_utc": target_end.isoformat(),
            "status": forecast_validity,
        },
        "snapshot_time_utc": pd.Timestamp(snapshot_time).isoformat(),
        "market_data_latest_utc": pd.Timestamp(
            latest_candle["candle_close_time_utc"]
        ).isoformat(),
        "generated_at": now.isoformat(),
        "snapshot_age_minutes": round(age_minutes, 2),
        "probabilities_are_calibrated": False,
        "forecasts": forecasts,
        "disclaimer": (
            "Experimental research forecasts. Probabilities are "
            "uncalibrated and are not trading signals or guarantees."
        ),
    }
