
import { useEffect, useState } from "react";
import type { UTCTimestamp } from "lightweight-charts";
import MarketChart from "./MarketChart";
import RelativePerformanceChart from "./RelativePerformanceChart";
import {
  getGoldCandles,
  getDXYCandles,
} from "../../services/marketApi";

type ChartCandle = {
  time: UTCTimestamp;
  open: number;
  high: number;
  low: number;
  close: number;
};

type MarketChartState = {
  data: ChartCandle[];
  loading: boolean;
  error: string;
  coverage: number;
  updatedAt: string;
  status: string;
};

const initialState: MarketChartState = {
  data: [],
  loading: true,
  error: "",
  coverage: 0,
  updatedAt: "",
  status: "loading",
};

function LiveMarkets() {
  const [interval, setInterval] = useState<60 | 240>(60);
  const [gold, setGold] = useState<MarketChartState>(initialState);
  const [dxy, setDxy] = useState<MarketChartState>(initialState);

  useEffect(() => {
    let active = true;

    const loadGold = async () => {
      try {
        const response = await getGoldCandles(
          interval,
          interval === 60 ? 24 : 48
        );

        if (!active) return;

        setGold({
          data: response.candles.map((candle) => ({
            time: candle.time as UTCTimestamp,
            open: candle.open,
            high: candle.high,
            low: candle.low,
            close: candle.close,
          })),
          loading: false,
          error: "",
          coverage: response.coverage_seconds,
          updatedAt: response.data_state.as_of,
          status: response.data_state.status,
        });
      } catch {
        if (!active) return;

        setGold((previous) => ({
          ...previous,
          loading: false,
          error: "Unable to load Gold market data.",
        }));
      }
    };

    const loadDXY = async () => {
      try {
        const response = await getDXYCandles(
          interval,
          interval === 60 ? 24 : 48
        );

        if (!active) return;

        setDxy({
          data: response.candles.map((candle) => ({
            time: candle.time as UTCTimestamp,
            open: candle.open,
            high: candle.high,
            low: candle.low,
            close: candle.close,
          })),
          loading: false,
          error: "",
          coverage: response.coverage_seconds,
          updatedAt: response.data_state.as_of,
          status: response.data_state.status,
        });
      } catch {
        if (!active) return;

        setDxy((previous) => ({
          ...previous,
          loading: false,
          error: "Unable to load DXY market data.",
        }));
      }
    };

    setGold((previous) => ({ ...previous, loading: true }));
    setDxy((previous) => ({ ...previous, loading: true }));

    loadGold();
    loadDXY();

    const timer = window.setInterval(() => {
      loadGold();
      loadDXY();
    }, 60000);

    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [interval]);

  const getDescription = (market: MarketChartState, source: string) => {
    if (market.loading) return "Loading market data...";
    if (market.error) return market.error;

    const coverageHours = (market.coverage / 3600).toFixed(1);

    const updated = market.updatedAt
      ? new Date(market.updatedAt).toLocaleTimeString()
      : "Unavailable";

    return `Source: ${source} · Coverage: ${coverageHours} hours · Updated: ${updated}`;
  };

  const getStatus = (market: MarketChartState) => {
    if (market.loading) return "LOADING";
    if (market.error) return "UNAVAILABLE";
    if (market.status === "delayed") return "DELAYED DATA";
    return "LIVE DATA";
  };

  return (
    <section className="mt-8">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white">Live Markets</h2>
          <p className="mt-1 text-sm text-slate-500">
            Gold market data and US Dollar Index
          </p>
        </div>

        <div className="flex gap-2">
          <button
            onClick={() => setInterval(60)}
            className={`rounded-lg px-4 py-2 text-sm ${
              interval === 60
                ? "bg-emerald-500 text-slate-950"
                : "border border-slate-700 text-slate-300"
            }`}
          >
            1 Hour
          </button>

          <button
            onClick={() => setInterval(240)}
            className={`rounded-lg px-4 py-2 text-sm ${
              interval === 240
                ? "bg-emerald-500 text-slate-950"
                : "border border-slate-700 text-slate-300"
            }`}
          >
            4 Hours
          </button>
        </div>
      </div>

      <div className="space-y-5">
        <div className="grid gap-5 xl:grid-cols-2">
          <MarketChart
            symbol="XAU/USD"
            title="Gold Spot Price"
            color="#eab308"
            data={gold.data}
            statusLabel={getStatus(gold)}
            description={getDescription(gold, "XAUS")}
          />

          <MarketChart
            symbol="DXY"
            title="US Dollar Index"
            color="#60a5fa"
            data={dxy.data}
            statusLabel={getStatus(dxy)}
            description={getDescription(dxy, "Yahoo Finance")}
          />
        </div>

        {gold.loading || dxy.loading ? (
          <p className="text-center text-sm text-slate-400">
            Updating relative performance...
          </p>
        ) : gold.error || dxy.error ? (
          <p className="text-sm text-amber-400">
            Comparison unavailable because one market data source failed.
          </p>
        ) : (
          <RelativePerformanceChart
            gold={gold.data}
            dxy={dxy.data}
          />
        )}
      </div>
    </section>
  );
}

export default LiveMarkets;
