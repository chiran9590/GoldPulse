
from pathlib import Path
import httpx
import pandas as pd
import yfinance as yf
from pandas.tseries.offsets import BDay
from app.config import settings

FRED_URL = "https://api.stlouisfed.org/fred/series/observations"
START_DATE = "2000-01-01"
CPI_START_DATE = "1999-01-01"

SERIES = {
    "fed_funds_rate": ("FEDFUNDS", "monthly"),
    "us_cpi": ("CPIAUCSL", "monthly"),
    "unemployment_rate": ("UNRATE", "monthly"),
    "nonfarm_payrolls": ("PAYEMS", "monthly"),
    "us_10y_yield": ("DGS10", "daily"),
}

BASE_DIR = Path(__file__).resolve().parents[2]
OUTPUT_DIR = BASE_DIR / "data"
OUTPUT_FILE = OUTPUT_DIR / "historical_gold_macro.csv"


def download_market_data(ticker, prefix):
    print(f"Downloading {ticker}...", flush=True)

    data = yf.download(
        ticker,
        start=START_DATE,
        interval="1d",
        auto_adjust=False,
        progress=False,
        threads=False,
    )

    if data.empty:
        raise RuntimeError(f"No data returned for {ticker}")

    if isinstance(data.columns, pd.MultiIndex):
        data.columns = data.columns.get_level_values(0)

    data.index = pd.to_datetime(data.index).tz_localize(None)
    data.index.name = "date"

    columns = ["Open", "High", "Low", "Close", "Volume"]
    data = data[[c for c in columns if c in data.columns]]
    data.columns = [f"{prefix}_{c.lower()}" for c in data.columns]

    print(f"{ticker}: {len(data)} records", flush=True)
    return data


def fred_request(series_id, params):
    response = httpx.get(
        FRED_URL,
        params={
            "series_id": series_id,
            "api_key": settings.fred_api_key,
            "file_type": "json",
            "limit": 100000,
            **params,
        },
        timeout=60,
    )

    if response.status_code != 200:
        raise RuntimeError(
            f"FRED request failed for {series_id}: "
            f"HTTP {response.status_code} - {response.text}"
        )

    return pd.DataFrame(response.json()["observations"])


def fetch_fred_series(series_id):
    print(f"Downloading FRED {series_id}...", flush=True)

    if series_id in {"DGS10", "VIXCLS"}:
        frame = fred_request(
            series_id,
            {"observation_start": START_DATE},
        )

        frame = frame[["date", "value"]].copy()
        frame["date"] = pd.to_datetime(frame["date"])
        frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
        frame = frame.dropna(subset=["value"])
        frame = frame.sort_values("date")
        frame["release_date"] = frame["date"]
        frame = frame.rename(columns={"date": "observation_date"})

    else:
        frames = []
        start = pd.Timestamp(
            CPI_START_DATE if series_id == "CPIAUCSL" else START_DATE
        )
        end = pd.Timestamp.today().normalize()

        while start <= end:
            chunk_end = min(
                start + pd.DateOffset(years=3) - pd.Timedelta(days=1),
                end,
            )

            chunk = fred_request(
                series_id,
                {
                    "observation_start": (
                        CPI_START_DATE if series_id == "CPIAUCSL" else START_DATE
                    ),
                    "realtime_start": start.strftime("%Y-%m-%d"),
                    "realtime_end": (
                        "9999-12-31"
                        if chunk_end >= end
                        else chunk_end.strftime("%Y-%m-%d")
                    ),
                    "output_type": 4,
                    "sort_order": "asc",
                },
            )

            frames.append(chunk)
            start = chunk_end + pd.Timedelta(days=1)

        frame = pd.concat(frames, ignore_index=True)
        frame = frame[["date", "realtime_start", "value"]].copy()
        frame["date"] = pd.to_datetime(frame["date"])
        frame["realtime_start"] = pd.to_datetime(frame["realtime_start"])
        frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
        frame = frame.dropna(subset=["value", "realtime_start"])
        frame = frame.sort_values(["realtime_start", "date"])
        frame = frame.rename(
            columns={
                "date": "observation_date",
                "realtime_start": "release_date",
            }
        )

    print(f"{series_id}: {len(frame)} records", flush=True)
    return frame


def add_economic_features(market):
    result = market.reset_index()
    result["date"] = pd.to_datetime(result["date"])
    result = result.sort_values("date")

    for feature, (series_id, frequency) in SERIES.items():
        observations = fetch_fred_series(series_id)

        if feature == "us_cpi":
            cpi = observations.sort_values("observation_date").copy()
            cpi_lookup = cpi.drop_duplicates(
                "observation_date",
                keep="first",
            ).set_index("observation_date")["value"]

            previous_dates = (
                cpi["observation_date"] - pd.DateOffset(months=12)
            )
            previous_values = previous_dates.map(cpi_lookup)

            cpi["cpi_yoy"] = (
                (cpi["value"] / previous_values) - 1
            ) * 100
            cpi["cpi_yoy"] = cpi["cpi_yoy"].ffill()
            observations = cpi

        observations["available_date"] = (
            observations["release_date"] + BDay(1)
        )

        observations = observations.sort_values(
            ["available_date", "observation_date"]
        )

        if feature == "nonfarm_payrolls":
            observations = observations.sort_values("observation_date")
            observations["us_employment_change"] = observations["value"].diff()

        observations = observations.rename(columns={"value": feature})

        columns = ["available_date", feature]

        if feature == "us_cpi":
            observations["cpi_available_date"] = observations["available_date"]
            columns.extend(["cpi_yoy", "cpi_available_date"])

        if feature == "unemployment_rate":
            observations["unemployment_available_date"] = observations["available_date"]
            columns.append("unemployment_available_date")

        if feature == "nonfarm_payrolls":
            columns.append("us_employment_change")

        observations = observations[columns].rename(
            columns={"available_date": "date"}
        )

        result["date"] = pd.to_datetime(result["date"]).astype("datetime64[ns]")
        observations["date"] = pd.to_datetime(observations["date"]).astype("datetime64[ns]")

        result = pd.merge_asof(
            result.sort_values("date"),
            observations.sort_values("date"),
            on="date",
            direction="backward",
        )

    for feature, series_id in [
        ("vix_close", "VIXCLS"),
    ]:
        observations = fetch_fred_series(series_id)
        observations = observations.sort_values("observation_date")
        observations["available_date"] = (
            observations["release_date"] + BDay(1)
        )
        observations = observations[
            ["available_date", "value"]
        ].rename(
            columns={
                "available_date": "date",
                "value": feature,
            }
        )
        result["date"] = pd.to_datetime(result["date"]).astype("datetime64[ns]")
        observations["date"] = pd.to_datetime(observations["date"]).astype("datetime64[ns]")
        result = pd.merge_asof(
            result.sort_values("date"),
            observations.sort_values("date"),
            on="date",
            direction="backward",
        )


    return result.set_index("date")


def create_targets(data):
    data["next_day_return_pct"] = (
        data["gold_close"].shift(-1) / data["gold_close"] - 1
    ) * 100

    data["next_week_return_pct"] = (
        data["gold_close"].shift(-5) / data["gold_close"] - 1
    ) * 100

    data["next_day_up"] = pd.Series(pd.NA, index=data.index, dtype="Int64")
    data["next_week_up"] = pd.Series(pd.NA, index=data.index, dtype="Int64")

    valid_day = data["next_day_return_pct"].notna()
    valid_week = data["next_week_return_pct"].notna()

    data.loc[valid_day, "next_day_up"] = (
        data.loc[valid_day, "next_day_return_pct"] > 0
    ).astype(int)

    data.loc[valid_week, "next_week_up"] = (
        data.loc[valid_week, "next_week_return_pct"] > 0
    ).astype(int)

    return data


def main():
    if not settings.fred_api_key:
        raise RuntimeError("FRED API key missing from backend .env")

    print("Starting historical data collection...", flush=True)

    gold = download_market_data("GC=F", "gold")
    dxy = download_market_data("DX-Y.NYB", "dxy")

    market = gold.join(dxy, how="left")

    print("Combining economic indicators...", flush=True)
    dataset = add_economic_features(market)
    dataset = create_targets(dataset)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(OUTPUT_FILE)

    print("\nDataset created:", OUTPUT_FILE)
    print("Rows:", len(dataset))
    print("Columns:", len(dataset.columns))
    print("Start:", dataset.index.min().date())
    print("End:", dataset.index.max().date())
    print("\nMissing values:")
    print(dataset.isna().sum())
    print("\nLast five records:")
    print(dataset.tail())


if __name__ == "__main__":
    main()
