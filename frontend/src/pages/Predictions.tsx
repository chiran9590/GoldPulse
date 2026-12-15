import { useCallback, useEffect, useState } from "react";
import {
  BrainCircuit,
  TrendingUp,
  TrendingDown,
  RefreshCw,
  AlertCircle,
  CalendarDays,
  Activity,
  BarChart3,
} from "lucide-react";

import {
  getLatestPredictions,
  startPredictionRefresh,
  getPredictionRefreshStatus,
  type LatestPredictionsResponse,
  type HorizonPrediction,
  type PredictionRefreshStatus,
} from "../services/marketApi";

function formatDate(value: string) {
  return new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

function formatTimestamp(value: string) {
  return new Date(value).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function PredictionCard({
  title,
  prediction,
}: {
  title: string;
  prediction: HorizonPrediction;
}) {
  const isUp = prediction.direction === "UP";
  const DirectionIcon = isUp ? TrendingUp : TrendingDown;

  return (
    <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-6">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm text-slate-400">{title}</p>
          <p className="mt-1 text-xs text-slate-500">
            {prediction.description}
          </p>
        </div>

        <div
          className={`rounded-lg p-3 ${
            isUp ? "bg-emerald-500/10" : "bg-red-500/10"
          }`}
        >
          <DirectionIcon
            size={24}
            className={isUp ? "text-emerald-400" : "text-red-400"}
          />
        </div>
      </div>

      <div className="mt-7 flex items-center gap-3">
        <h2
          className={`text-3xl font-bold ${
            isUp ? "text-emerald-400" : "text-red-400"
          }`}
        >
          {prediction.direction}
        </h2>
        <span className="text-sm text-slate-500">
          Predicted direction
        </span>
      </div>

      <div className="mt-7 space-y-4">
        <div>
          <div className="mb-2 flex justify-between text-sm">
            <span className="text-emerald-400">Probability UP</span>
            <span className="font-semibold text-white">
              {(prediction.probability_up * 100).toFixed(2)}%
            </span>
          </div>

          <div className="h-2 overflow-hidden rounded-full bg-slate-700">
            <div
              className="h-full rounded-full bg-emerald-400"
              style={{
                width: `${prediction.probability_up * 100}%`,
              }}
            />
          </div>
        </div>

        <div>
          <div className="mb-2 flex justify-between text-sm">
            <span className="text-red-400">Probability DOWN</span>
            <span className="font-semibold text-white">
              {(prediction.probability_down * 100).toFixed(2)}%
            </span>
          </div>

          <div className="h-2 overflow-hidden rounded-full bg-slate-700">
            <div
              className="h-full rounded-full bg-red-400"
              style={{
                width: `${prediction.probability_down * 100}%`,
              }}
            />
          </div>
        </div>
      </div>

      <div className="mt-7 border-t border-slate-800 pt-4">
        <p className="text-xs text-slate-500">Selected model</p>
        <p className="mt-1 font-medium text-white">
          {prediction.model}
        </p>
      </div>

      <div className="mt-5 border-t border-slate-800 pt-4">
        <h3 className="text-sm font-semibold text-white">
          Most Important Model Features
        </h3>
        <p className="mt-1 text-xs text-slate-500">
          Global feature importance · Not a daily causal explanation
        </p>

        <div className="mt-4 space-y-3">
          {prediction.top_features?.map((item) => (
            <div key={item.feature}>
              <div className="mb-1 flex justify-between gap-3 text-xs">
                <span className="capitalize text-slate-300">
                  {item.feature.replace(/_/g, " ")}
                </span>
                <span className="text-purple-300">
                  {(item.importance * 100).toFixed(2)}%
                </span>
              </div>

              <div className="h-1.5 overflow-hidden rounded-full bg-slate-700">
                <div
                  className="h-full rounded-full bg-purple-400"
                  style={{ width: `${item.importance * 100}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {prediction.imputed_features.length > 0 && (
        <div className="mt-4 rounded-lg bg-amber-500/10 p-3">
          <p className="text-xs text-amber-300">
            Missing input values handled by model preprocessing:
          </p>
          <p className="mt-1 break-words text-xs text-slate-400">
            {prediction.imputed_features.join(", ")}
          </p>
        </div>
      )}
    </div>
  );
}

export default function Predictions() {
  const [data, setData] = useState<LatestPredictionsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [refreshMessage, setRefreshMessage] = useState("");
  const [refreshStatus, setRefreshStatus] =
    useState<PredictionRefreshStatus | null>(null);

  const loadPredictions = useCallback(async () => {
    try {
      setLoading(true);
      setError("");

      const result = await getLatestPredictions();
      setData(result);
    } catch (err) {
      console.error("Prediction API error:", err);
      setError(
        "Unable to load predictions. Check that the backend is running and try again."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  const refreshPredictions = useCallback(async () => {
    try {
      setRefreshing(true);
      setError("");
      setRefreshMessage("Starting data refresh...");

      const started = await startPredictionRefresh();

      if (started.status === "failed") {
        throw new Error(started.message);
      }

      setRefreshMessage("Downloading Gold, DXY and economic data...");

      const maxAttempts = 600;

      for (let attempt = 0; attempt < maxAttempts; attempt++) {
        await new Promise(resolve => window.setTimeout(resolve, 3000));

        const status = await getPredictionRefreshStatus();
        setRefreshStatus(status);

        if (status.status === "success") {
          setRefreshMessage("Refresh completed. Loading new predictions...");

          const result = await getLatestPredictions();
          setData(result);
          await loadRefreshStatus();
          setRefreshMessage("Predictions updated successfully.");
          return;
        }

        if (status.status === "failed") {
          throw new Error(status.message || "Data refresh failed");
        }

        setRefreshMessage(
          status.message || "Downloading data and generating predictions..."
        );
      }

      throw new Error("Refresh is taking too long. Check the backend status.");
    } catch (err) {
      console.error("Prediction refresh error:", err);
      setError(
        err instanceof Error
          ? err.message
          : "Unable to refresh predictions."
      );
      setRefreshMessage("");
    } finally {
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadPredictions();
  }, [loadPredictions]);

  const loadRefreshStatus = useCallback(async () => {
    try {
      const status = await getPredictionRefreshStatus();
      setRefreshStatus(status);
    } catch (err) {
      console.error("Refresh status error:", err);
    }
  }, []);

  useEffect(() => {
    loadRefreshStatus();

    const interval = window.setInterval(loadRefreshStatus, 30000);

    return () => window.clearInterval(interval);
  }, [loadRefreshStatus]);

  if (loading && !data) {
    return (
      <div className="flex min-h-[400px] flex-col items-center justify-center text-slate-400">
        <RefreshCw className="mb-4 animate-spin text-purple-400" size={32} />
        <p>Loading AI predictions...</p>
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="rounded-xl border border-red-500/20 bg-[#101A2A] p-8 text-center">
        <AlertCircle className="mx-auto mb-3 text-red-400" size={32} />
        <h2 className="text-lg font-semibold text-white">
          Prediction service unavailable
        </h2>
        <p className="mt-2 text-sm text-slate-400">{error}</p>
        <button
          onClick={loadPredictions}
          className="mt-5 rounded-lg bg-purple-500 px-5 py-2 text-sm font-semibold text-white hover:bg-purple-600"
        >
          Try Again
        </button>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-3">
            <BrainCircuit className="text-purple-400" size={30} />
            <h1 className="text-2xl font-bold text-white">
              AI Predictions
            </h1>
          </div>
          <p className="mt-2 text-sm text-slate-400">
            Machine learning forecasts for COMEX gold futures.
          </p>
        </div>

        <button
          onClick={refreshPredictions}
          disabled={loading || refreshing}
          className="flex items-center justify-center gap-2 rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 transition hover:bg-slate-800 disabled:opacity-50"
        >
          <RefreshCw
            size={16}
            className={loading || refreshing ? "animate-spin" : ""}
          />
          {refreshing ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      {refreshMessage && (
        <div className="rounded-lg border border-purple-500/20 bg-purple-500/10 p-3 text-sm text-purple-300">
          <div className="flex items-center gap-2">
            {refreshing && (
              <RefreshCw size={16} className="animate-spin" />
            )}
            {refreshMessage}
          </div>
        </div>
      )}

      {refreshStatus && (
        <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-semibold text-white">
                Data Update Status
              </h3>
              <p className="mt-1 text-sm text-slate-400">
                {refreshStatus.message}
              </p>
            </div>

            <span
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                refreshStatus.status === "success"
                  ? "bg-emerald-500/10 text-emerald-400"
                  : refreshStatus.status === "running"
                  ? "bg-blue-500/10 text-blue-400"
                  : refreshStatus.status === "failed"
                  ? "bg-red-500/10 text-red-400"
                  : "bg-slate-700 text-slate-300"
              }`}
            >
              {refreshStatus.status.toUpperCase()}
            </span>
          </div>

          <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <p className="text-xs text-slate-500">Last Successful Refresh</p>
              <p className="mt-1 text-sm font-medium text-white">
                {refreshStatus.last_successful_at
                  ? formatTimestamp(refreshStatus.last_successful_at)
                  : "Not available"}
              </p>
            </div>

            <div>
              <p className="text-xs text-slate-500">Market Data Date</p>
              <p className="mt-1 text-sm font-medium text-white">
                {refreshStatus.prediction_as_of
                  ? formatDate(refreshStatus.prediction_as_of)
                  : "Not available"}
              </p>
            </div>

            <div>
              <p className="text-xs text-slate-500">News Collection</p>
              <p className="mt-1 text-sm font-medium text-white">
                {refreshStatus.news_status
                  ? `${refreshStatus.news_status.toUpperCase()} · ${refreshStatus.news_count ?? 0} articles`
                  : "Not available"}
              </p>
            </div>

            <div>
              <p className="text-xs text-slate-500">Dataset Records</p>
              <p className="mt-1 text-sm font-medium text-white">
                {refreshStatus.feature_rows?.toLocaleString("en-IN") ?? "—"}
              </p>
              <p className="text-xs text-slate-500">Feature rows</p>
            </div>
          </div>

          {refreshStatus.news_error && (
            <p className="mt-4 text-xs text-amber-400">
              News warning: {refreshStatus.news_error}
            </p>
          )}
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-amber-500/20 bg-amber-500/10 p-3 text-sm text-amber-300">
          Refresh failed. Showing the last successfully loaded predictions.
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
          <div className="flex items-center gap-2 text-slate-400">
            <BarChart3 size={18} />
            <span className="text-sm">Gold Futures Close</span>
          </div>
          <p className="mt-4 text-2xl font-bold text-white">
            ${data.market_data.gold_close.toLocaleString("en-US", {
              minimumFractionDigits: 2,
              maximumFractionDigits: 2,
            })}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            GC=F · Yahoo Finance
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
          <div className="flex items-center gap-2 text-slate-400">
            <Activity size={18} />
            <span className="text-sm">US Dollar Index (DXY)</span>
          </div>
          <p className="mt-4 text-2xl font-bold text-white">
            {data.market_data.dxy_close.toFixed(3)}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Model input · Yahoo Finance
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
          <div className="flex items-center gap-2 text-slate-400">
            <CalendarDays size={18} />
            <span className="text-sm">Prediction As Of</span>
          </div>
          <p className="mt-4 text-xl font-bold text-white">
            {formatDate(data.prediction_as_of)}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Latest historical market data
          </p>
        </div>
      </div>

      <div>
        <h2 className="mb-4 text-lg font-semibold text-white">
          Gold Price Direction Forecast
        </h2>

        <div className="grid gap-5 lg:grid-cols-2">
          <PredictionCard
            title="Next Trading Day"
            prediction={data.predictions.next_day}
          />

          <PredictionCard
            title="Next 5 Trading Sessions"
            prediction={data.predictions.next_week}
          />
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
        <h3 className="font-semibold text-white">
          Model Information
        </h3>

        <p className="mt-2 text-sm leading-6 text-slate-400">
          These models predict the direction of COMEX gold futures (GC=F),
          using historical gold prices, DXY and US economic indicators.
          They do not predict the direction of the US Dollar Index.
        </p>

        <p className="mt-3 text-sm leading-6 text-amber-300">
          {data.model_note}
        </p>

        <div className="mt-4 border-t border-slate-800 pt-3">
          <p className="text-xs text-slate-500">
            Last prediction generated: {formatTimestamp(data.generated_at)}
          </p>
        </div>
      </div>
    </div>
  );
}
