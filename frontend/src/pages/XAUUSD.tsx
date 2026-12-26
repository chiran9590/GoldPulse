import { useEffect, useState } from "react";
import {
  Activity,
  BrainCircuit,
  RefreshCw,
  AlertCircle,
  ChartCandlestick,
  Clock,
} from "lucide-react";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

type ForecastModel = {
  model: string;
  transition: string;
  timeframe: string;
  prediction: "Bullish" | "Bearish" | "Sideways";
  probabilities: Record<string, number>;
  feature_count: number;
  probabilities_are_calibrated: boolean;
  validation: {
    accuracy: number | null;
    balanced_accuracy: number | null;
    macro_f1: number | null;
  };
  latest_candle_close_utc: string;
};

type SessionInfo = {
  name: string;
  date: string;
  start_utc: string;
  end_utc: string;
  status?: string;
};

type ForecastResponse = {
  symbol: string;
  forecast_type: string;
  status: string;
  forecast_validity: "upcoming" | "in_progress" | "expired";
  market_status: string;
  data_status: string;
  is_stale: boolean;
  stale_reason: string | null;
  input_session: SessionInfo;
  target_session: SessionInfo;
  snapshot_time_utc: string;
  market_data_latest_utc: string;
  generated_at: string;
  snapshot_age_minutes: number;
  probabilities_are_calibrated: boolean;
  forecasts: Record<string, ForecastModel>;
  disclaimer: string;
};

function predictionColor(prediction: string) {
  if (prediction === "Bullish") return "text-emerald-400";
  if (prediction === "Bearish") return "text-red-400";
  return "text-amber-400";
}

function statusColor(status: string) {
  if (status === "upcoming" || status === "fresh") {
    return "text-emerald-400 border-emerald-500/20 bg-emerald-500/5";
  }
  if (status === "in_progress") {
    return "text-amber-300 border-amber-500/20 bg-amber-500/5";
  }
  return "text-red-300 border-red-500/20 bg-red-500/5";
}

function formatDate(value: string) {
  return new Date(value).toLocaleString();
}

export default function XAUUSD() {
  const [data, setData] = useState<ForecastResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchForecast = async () => {
    try {
      setLoading(true);
      setError("");

      const response = await fetch(`${API_BASE}/api/xauusd/forecast`);

      if (!response.ok) {
        const result = await response.json();
        throw new Error(result.detail || "Unable to fetch XAUUSD forecast");
      }

      const result: ForecastResponse = await response.json();
      setData(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchForecast();
    const interval = setInterval(fetchForecast, 60000);
    return () => clearInterval(interval);
  }, []);

  const forecast = data ? Object.values(data.forecasts)[0] : undefined;

  return (
    <div className="space-y-8">
      <div>
        <p className="text-sm font-medium uppercase tracking-widest text-emerald-400">
          GoldPulse / AI Forecasting
        </p>
        <h1 className="mt-2 text-3xl font-bold text-white">XAUUSD</h1>
        <p className="mt-2 text-slate-400">
          Experimental AI forecasts for the next chronological gold trading session.
        </p>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">
        <div>
          <p className="font-semibold text-amber-300">
            Experimental AI Forecast
          </p>
          <p className="mt-1 text-sm text-slate-400">
            Selected transition-specific models. Probabilities are not calibrated.
          </p>
        </div>
        <button
          onClick={fetchForecast}
          disabled={loading}
          className="flex items-center gap-2 rounded-lg border border-slate-700 px-4 py-2 text-sm text-white hover:bg-slate-800 disabled:opacity-50"
        >
          <RefreshCw size={16} className={loading ? "animate-spin" : ""} />
          Refresh
        </button>
      </div>

      {loading && !data && (
        <div className="rounded-xl border border-slate-800 bg-[#111B2D] p-8 text-center text-slate-400">
          Loading XAUUSD forecast...
        </div>
      )}

      {error && (
        <div className="flex items-center gap-3 rounded-xl border border-red-500/20 bg-red-500/5 p-4 text-red-300">
          <AlertCircle size={20} />
          <p className="text-sm">{error}</p>
        </div>
      )}

      {data && (
        <>
          {data.is_stale && (
            <div className="flex items-start gap-3 rounded-xl border border-red-500/20 bg-red-500/5 p-4">
              <AlertCircle size={20} className="mt-0.5 text-red-300" />
              <div>
                <p className="font-semibold text-red-300">
                  Market data is stale
                </p>
                <p className="mt-1 text-sm text-slate-400">
                  {data.stale_reason || "The latest available market data is outdated."}
                  {" "}This prediction must not be treated as a live forecast.
                </p>
              </div>
            </div>
          )}

          <div className="rounded-xl border border-slate-800 bg-[#111B2D] p-5">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <p className="text-sm text-slate-400">Forecast transition</p>
                <h2 className="mt-1 text-2xl font-bold text-white">
                  {data.input_session.name} → {data.target_session.name}
                </h2>
                <p className="mt-1 text-sm text-slate-400">
                  {data.input_session.date} → {data.target_session.date}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <span className={`rounded-full border px-3 py-1 text-xs font-medium ${statusColor(data.forecast_validity)}`}>
                  {data.forecast_validity.replaceAll("_", " ").toUpperCase()}
                </span>
                <span className={`rounded-full border px-3 py-1 text-xs font-medium ${statusColor(data.data_status)}`}>
                  DATA {data.data_status.toUpperCase()}
                </span>
              </div>
            </div>
            <div className="mt-5 grid gap-4 border-t border-slate-800 pt-5 sm:grid-cols-2">
              <div>
                <p className="text-xs text-slate-500">Input session</p>
                <p className="mt-1 text-sm text-white">{data.input_session.name}</p>
                <p className="mt-1 text-xs text-slate-500">
                  {formatDate(data.input_session.start_utc)} – {formatDate(data.input_session.end_utc)}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Target session</p>
                <p className="mt-1 text-sm text-white">{data.target_session.name}</p>
                <p className="mt-1 text-xs text-slate-500">
                  {formatDate(data.target_session.start_utc)} – {formatDate(data.target_session.end_utc)}
                </p>
              </div>
            </div>
          </div>

          {forecast && (
            <div className="rounded-xl border border-slate-800 bg-[#111B2D] p-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <BrainCircuit size={20} className="text-emerald-400" />
                  <h2 className="font-semibold text-white">Selected transition model</h2>
                </div>
                <span className="rounded-full border border-slate-700 px-3 py-1 text-xs text-slate-400">
                  {forecast.timeframe} model
                </span>
              </div>

              <p className="mt-5 text-sm text-slate-400">{forecast.transition}</p>
              <h3 className={`mt-2 text-4xl font-bold ${predictionColor(forecast.prediction)}`}>
                {forecast.prediction}
              </h3>
              <p className="mt-2 text-xs text-slate-500">{forecast.model}</p>

              <div className="mt-8 space-y-5">
                {["Bullish", "Bearish", "Sideways"].map((label) => {
                  const value = forecast.probabilities[label] ?? 0;

                  return (
                    <div key={label}>
                      <div className="mb-2 flex justify-between text-sm">
                        <span className="text-slate-400">{label}</span>
                        <span className="text-white">{value.toFixed(2)}%</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-slate-800">
                        <div
                          className={`h-full rounded-full ${
                            label === "Bullish"
                              ? "bg-emerald-400"
                              : label === "Bearish"
                                ? "bg-red-400"
                                : "bg-amber-400"
                          }`}
                          style={{ width: `${Math.min(value, 100)}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="mt-8 grid gap-4 border-t border-slate-800 pt-5 text-sm sm:grid-cols-2">
                <div>
                  <p className="text-slate-500">Input features</p>
                  <p className="mt-1 text-white">{forecast.feature_count}</p>
                </div>
                <div>
                  <p className="text-slate-500">Model validation</p>
                  <p className="mt-1 text-amber-300">Experimental holdout model</p>
                </div>
                <div>
                  <p className="text-slate-500">Probability calibration</p>
                  <p className="mt-1 text-amber-300">Not calibrated</p>
                </div>
                <div>
                  <p className="text-slate-500">Latest model candle</p>
                  <p className="mt-1 text-slate-300">
                    {formatDate(forecast.latest_candle_close_utc)}
                  </p>
                </div>
              </div>
            </div>
          )}

          <div className="rounded-xl border border-slate-800 bg-[#111B2D] p-5">
            <div className="flex items-center gap-2">
              <Activity size={20} className="text-emerald-400" />
              <h2 className="font-semibold text-white">Forecast information</h2>
            </div>
            <div className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
              <div>
                <p className="text-slate-500">Market status</p>
                <p className="mt-1 capitalize text-slate-300">{data.market_status}</p>
              </div>
              <div>
                <p className="text-slate-500">Snapshot age</p>
                <p className="mt-1 text-slate-300">
                  {Math.round(data.snapshot_age_minutes).toLocaleString()} minutes
                </p>
              </div>
              <div>
                <p className="text-slate-500">Latest market data (UTC)</p>
                <p className="mt-1 text-slate-300">{formatDate(data.market_data_latest_utc)}</p>
              </div>
              <div>
                <p className="text-slate-500">Snapshot time (UTC)</p>
                <p className="mt-1 text-slate-300">{formatDate(data.snapshot_time_utc)}</p>
              </div>
              <div>
                <p className="text-slate-500">Generated</p>
                <p className="mt-1 text-slate-300">{formatDate(data.generated_at)}</p>
              </div>
              <div>
                <p className="text-slate-500">Probability calibration</p>
                <p className="mt-1 text-amber-300">Uncalibrated</p>
              </div>
            </div>
          </div>
        </>
      )}

      <div className="rounded-xl border border-slate-800 bg-[#111B2D] p-5">
        <div className="flex items-center gap-2">
          <ChartCandlestick size={20} className="text-emerald-400" />
          <h2 className="font-semibold text-white">Forecast methodology</h2>
        </div>
        <p className="mt-3 text-sm leading-6 text-slate-400">
          The forecast uses the latest completed 15-minute market snapshot,
          technical indicators, point-in-time economic releases and available
          geopolitical news features. A transition-specific model predicts the
          next chronological trading session. The selected model uses its
          validated feature pipeline and saved preprocessing artifacts.
          Outputs are experimental, probabilities are uncalibrated, and
          predictions are not trading signals or guarantees.
        </p>
        <div className="mt-4 flex items-center gap-2 text-xs text-slate-500">
          <Clock size={14} />
          Automatically refreshes every 60 seconds.
        </div>
        <p className="mt-3 text-xs text-slate-500">{data?.disclaimer}</p>
      </div>
    </div>
  );
}
