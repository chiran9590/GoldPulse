
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  CalendarDays,
  RefreshCw,
  TrendingUp,
  TrendingDown,
  BarChart3,
  History,
} from "lucide-react";

import {
  getLatestPatternAnalysis,
  startPatternRefresh,
  getPatternRefreshStatus,
  type HistoricalPatternResponse,
  type HistoricalHorizonAnalysis,
} from "../services/marketApi";

function formatDate(value: string) {
  return new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

function formatReturn(value: number | null) {
  if (value === null || value === undefined) return "—";
  return `${value > 0 ? "+" : ""}${value.toFixed(4)}%`;
}

function HorizonCard({
  title,
  data,
  experimental = false,
}: {
  title: string;
  data: HistoricalHorizonAnalysis;
  experimental?: boolean;
}) {
  const diagnostics = data.distance_diagnostics;

  return (
    <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-purple-500/10 p-3">
          <Activity className="text-purple-400" size={23} />
        </div>
        <div>
          <h2 className="font-semibold text-white">{title}</h2>
          <p className="text-xs text-slate-500">{data.description}</p>
        </div>
      </div>

      {experimental && (
        <div className="mt-4 rounded-lg border border-amber-500/20 bg-amber-500/5 px-3 py-2 text-xs text-amber-300">
          Experimental · Historical context only · Not a reliable forecast
        </div>
      )}

      <div className="mt-6 grid grid-cols-2 gap-4">
        <div>
          <p className="text-xs text-slate-500">Historical UP</p>
          <p className="mt-1 text-2xl font-bold text-emerald-400">
            {data.up_count}
          </p>
        </div>
        <div>
          <p className="text-xs text-slate-500">Historical DOWN</p>
          <p className="mt-1 text-2xl font-bold text-red-400">
            {data.down_count}
          </p>
        </div>
        <div>
          <p className="text-xs text-slate-500">Average Return</p>
          <p className={`mt-1 text-xl font-bold ${
            data.average_return_pct === null
              ? "text-slate-400"
              : data.average_return_pct >= 0
              ? "text-emerald-400"
              : "text-red-400"
          }`}>
            {formatReturn(data.average_return_pct)}
          </p>
        </div>
        <div>
          <p className="text-xs text-slate-500">Median Return</p>
          <p className={`mt-1 text-xl font-bold ${
            data.median_return_pct === null
              ? "text-slate-400"
              : data.median_return_pct >= 0
              ? "text-emerald-400"
              : "text-red-400"
          }`}>
            {formatReturn(data.median_return_pct)}
          </p>
        </div>
      </div>

      <div className="mt-6 border-t border-slate-800 pt-4">
        <div className="mb-2 flex justify-between text-sm">
          <span className="text-slate-400">Historical UP frequency</span>
          <span className="font-semibold text-white">
            {(data.up_frequency * 100).toFixed(1)}%
          </span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-slate-700">
          <div
            className="h-full rounded-full bg-emerald-400"
            style={{ width: `${data.up_frequency * 100}%` }}
          />
        </div>
        <p className="mt-2 text-xs text-slate-500">
          Based on {data.match_count} historical matches; not a forecast probability.
        </p>
      </div>

      <div className="mt-5 border-t border-slate-800 pt-4">
        <h3 className="mb-3 text-sm font-semibold text-white">
          Match Similarity Diagnostics
        </h3>
        <div className="grid grid-cols-2 gap-4">
          {[
            ["Average distance", diagnostics.average_match_distance],
            ["Median distance", diagnostics.median_match_distance],
            ["Worst distance", diagnostics.worst_match_distance],
            ["Relative distance", diagnostics.relative_match_distance],
          ].map(([label, value]) => (
            <div key={String(label)}>
              <p className="text-xs text-slate-500">{label}</p>
              <p className="mt-1 font-semibold text-slate-200">
                {typeof value === "number" ? value.toFixed(4) : "—"}
              </p>
            </div>
          ))}
        </div>
        <p className="mt-3 text-xs leading-5 text-slate-500">
          Distance measures historical feature similarity. Lower values indicate
          closer matches. These diagnostics are not confidence scores.
        </p>
      </div>
    </div>
  );
}

export default function HistoricalPatterns() {
  const [data, setData] = useState<HistoricalPatternResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastRefreshedAt, setLastRefreshedAt] = useState<Date | null>(null);
  const [refreshStage, setRefreshStage] = useState("");

  const refreshPatterns = useCallback(async () => {
    try {
      setLoading(true);
      setError("");
      setRefreshStage("Starting historical pattern refresh...");

      await startPatternRefresh();

      let status;

      while (true) {
        await new Promise((resolve) => setTimeout(resolve, 2000));
        status = await getPatternRefreshStatus();
        setRefreshStage(status.stage || status.message);

        if (status.status === "success") break;

        if (status.status === "failed") {
          throw new Error(status.message);
        }
      }

      const result = await getLatestPatternAnalysis();
      setData(result);
      setLastRefreshedAt(new Date());
      setRefreshStage("");
    } catch (err) {
      console.error("Pattern refresh error:", err);
      setError(
        err instanceof Error
          ? err.message
          : "Unable to refresh historical patterns."
      );
      setRefreshStage("");
    } finally {
      setLoading(false);
    }
  }, []);

  const loadPatterns = useCallback(async () => {
    try {
      setLoading(true);
      setError("");

      const result = await getLatestPatternAnalysis();

      setData(result);
      setLastRefreshedAt(new Date());
    } catch (err) {
      console.error("Pattern API error:", err);
      setError("Unable to load historical patterns.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadPatterns();
  }, [loadPatterns]);

  if (loading && !data) {
    return (
      <div className="flex min-h-[400px] flex-col items-center justify-center text-slate-400">
        <RefreshCw className="mb-4 animate-spin text-purple-400" size={32} />
        <p>Loading historical market patterns...</p>
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="rounded-xl border border-red-500/20 bg-[#101A2A] p-8 text-center">
        <AlertCircle className="mx-auto mb-3 text-red-400" size={32} />
        <h2 className="text-lg font-semibold text-white">
          Historical pattern service unavailable
        </h2>
        <p className="mt-2 text-sm text-slate-400">{error}</p>
        <button
          onClick={loadPatterns}
          className="mt-5 rounded-lg bg-purple-500 px-5 py-2 text-sm font-semibold text-white hover:bg-purple-600"
        >
          Try Again
        </button>
      </div>
    );
  }

  if (!data) return null;

  const nextSession = data.historical_analysis["Next session"];
  const nextFive = data.historical_analysis["Next five sessions"];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-3">
            <History className="text-purple-400" size={30} />
            <h1 className="text-2xl font-bold text-white">
              Historical Pattern Analysis
            </h1>
          </div>
          <p className="mt-2 text-sm text-slate-400">
            Discover historical gold market conditions similar to the latest market environment.
          </p>
        </div>

        <button
          onClick={refreshPatterns}
          disabled={loading}
          className="flex items-center justify-center gap-2 rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 hover:bg-slate-800 disabled:opacity-50"
        >
          <RefreshCw size={16} className={loading ? "animate-spin" : ""} />
          {loading ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      {loading && refreshStage && (
        <div className="rounded-lg border border-purple-500/20 bg-purple-500/5 px-4 py-3 text-sm text-purple-300">
          <RefreshCw className="mr-2 inline animate-spin" size={15} />
          {refreshStage}
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-red-500/20 bg-red-500/5 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
          <div className="flex items-center gap-2 text-slate-400">
            <BarChart3 size={18} />
            <span className="text-sm">Instrument</span>
          </div>
          <p className="mt-4 text-xl font-bold text-white">{data.instrument}</p>
          <p className="mt-1 text-xs text-slate-500">{data.instrument_name}</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
          <div className="flex items-center gap-2 text-slate-400">
            <CalendarDays size={18} />
            <span className="text-sm">Analysis As Of</span>
          </div>
          <p className="mt-4 text-xl font-bold text-white">
            {formatDate(data.analysis_as_of)}
          </p>
          <p className="mt-1 text-xs text-slate-500">Latest gold data date</p>
          <p className="mt-2 text-xs text-slate-400">
            Last refreshed:{" "}
            {lastRefreshedAt
              ? lastRefreshedAt.toLocaleTimeString([], {
                  hour: "2-digit",
                  minute: "2-digit",
                  second: "2-digit",
                })
              : "Not refreshed yet"}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
          <div className="flex items-center gap-2 text-slate-400">
            <Activity size={18} />
            <span className="text-sm">Historical Matches</span>
          </div>
          <p className="mt-4 text-2xl font-bold text-white">
            {nextSession.match_count + nextFive.match_count}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Across both analysis horizons
          </p>
        </div>
      </div>

      <div>
        <h2 className="mb-4 text-lg font-semibold text-white">
          Historical Market Summary
        </h2>
        <div className="grid gap-5 lg:grid-cols-2">
          <HorizonCard title="Next Trading Session" data={nextSession} />
          <HorizonCard
            title="Next 5 Trading Sessions"
            data={nextFive}
            experimental
          />
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
        <h2 className="mb-4 text-lg font-semibold text-white">
          Similar Historical Market Conditions
        </h2>

        {[
          { title: "Next Trading Session", data: nextSession },
          { title: "Next 5 Trading Sessions", data: nextFive },
        ].map((section) => (
          <div key={section.title} className="mb-7 last:mb-0">
            <h3 className="mb-3 font-medium text-purple-300">
              {section.title}
            </h3>

            <div className="overflow-x-auto">
              <table className="w-full min-w-[850px] text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-700 text-xs text-slate-500">
                    <th className="px-3 py-3">Rank</th>
                    <th className="px-3 py-3">Historical Date</th>
                    <th className="px-3 py-3">Similarity Distance</th>
                    <th className="px-3 py-3">Macro Freshness</th>
                    <th className="px-3 py-3">Direction</th>
                    <th className="px-3 py-3">Next Day Return</th>
                    <th className="px-3 py-3">Next 5 Sessions Return</th>
                  </tr>
                </thead>
                <tbody>
                  {section.data.matches.map((match) => {
                    const isUp = match.historical_direction === "UP";

                    return (
                      <tr
                        key={`${section.title}-${match.rank}`}
                        className="border-b border-slate-800/70 text-slate-300"
                      >
                        <td className="px-3 py-3">{match.rank}</td>
                        <td className="px-3 py-3">{formatDate(match.date)}</td>
                        <td className="px-3 py-3">
                          {match.distance.toFixed(4)}
                        </td>
                        <td className="px-3 py-3">
                          <div>
                            <span className={`font-medium ${
                              match.macro_freshness === "Fresh"
                                ? "text-emerald-400"
                                : match.macro_freshness === "Moderately stale"
                                ? "text-amber-400"
                                : match.macro_freshness === "Unknown"
                                ? "text-slate-400"
                                : "text-red-400"
                            }`}>
                              {match.macro_freshness}
                            </span>
                            <p className="mt-1 text-xs text-slate-500">
                              CPI: {match.cpi_staleness_days ?? "—"}d
                              {" · "}
                              Unemployment: {match.unemployment_staleness_days ?? "—"}d
                            </p>
                          </div>
                        </td>
                        <td className="px-3 py-3">
                          <span className={`inline-flex items-center gap-1 ${
                            isUp ? "text-emerald-400" : "text-red-400"
                          }`}>
                            {isUp
                              ? <TrendingUp size={15} />
                              : <TrendingDown size={15} />}
                            {match.historical_direction}
                          </span>
                        </td>
                        <td className="px-3 py-3">
                          {formatReturn(match.next_day_return_pct)}
                        </td>
                        <td className="px-3 py-3">
                          {formatReturn(match.next_week_return_pct)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        ))}
      </div>

      <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-5">
        <h3 className="font-semibold text-amber-300">
          Important Interpretation
        </h3>
        <p className="mt-2 text-sm leading-6 text-slate-400">
          {data.disclaimer}
        </p>
        <p className="mt-2 text-sm leading-6 text-slate-400">
          Next-session matching is experimental. Five-session matching is
          provided for historical context only because its validation did not
          outperform the historical baseline reliably. Historical frequencies
          are not calibrated probabilities or trading signals.
        </p>
      </div>
    </div>
  );
}
