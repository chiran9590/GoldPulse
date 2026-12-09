
import { useCallback, useEffect, useState } from "react";
import {
  BrainCircuit,
  RefreshCw,
  TrendingUp,
  TrendingDown,
  Minus,
  Activity,
} from "lucide-react";

import {
  getGoldCandles,
  getDXYCandles,
  getEconomicIndicators,
  getCpiInflation,
  type GoldCandle,
  type EconomicIndicator,
} from "../services/marketApi";

type Trend = {
  direction: "up" | "down" | "flat" | "unavailable";
  change: number | null;
};

type InsightsData = {
  gold: GoldCandle[];
  dxy: GoldCandle[];
  indicators: EconomicIndicator[];
  inflation: number | null;
};

const emptyData: InsightsData = {
  gold: [],
  dxy: [],
  indicators: [],
  inflation: null,
};

function calculateTrend(candles: GoldCandle[]): Trend {
  const valid = [...candles]
    .filter((c) => Number.isFinite(c.close) && c.close > 0)
    .sort((a, b) => a.time - b.time);

  if (valid.length < 2) {
    return { direction: "unavailable", change: null };
  }

  const first = valid[0].close;
  const last = valid[valid.length - 1].close;
  const change = ((last - first) / first) * 100;

  return {
    direction:
      change > 0.1 ? "up" : change < -0.1 ? "down" : "flat",
    change,
  };
}

function findIndicator(
  indicators: EconomicIndicator[],
  key: string
) {
  return indicators.find(
    (item) => item.key === key && item.status === "available"
  );
}

function formatValue(
  indicator: EconomicIndicator | undefined
) {
  if (!indicator || indicator.value === null) return "Unavailable";

  return `${indicator.value.toFixed(2)} ${indicator.unit}`;
}

function TrendIcon({ direction }: { direction: Trend["direction"] }) {
  if (direction === "up") {
    return <TrendingUp size={17} className="text-emerald-400" />;
  }

  if (direction === "down") {
    return <TrendingDown size={17} className="text-red-400" />;
  }

  return <Minus size={17} className="text-slate-400" />;
}

function App() {
  const [data, setData] = useState<InsightsData>(emptyData);
  const [loading, setLoading] = useState(true);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const loadInsights = useCallback(async () => {
    setLoading(true);

    const results = await Promise.allSettled([
      getGoldCandles(60, 24),
      getDXYCandles(60, 24),
      getEconomicIndicators(),
      getCpiInflation(),
    ]);

    setData({
      gold:
        results[0].status === "fulfilled"
          ? results[0].value.candles
          : [],
      dxy:
        results[1].status === "fulfilled"
          ? results[1].value.candles
          : [],
      indicators:
        results[2].status === "fulfilled"
          ? results[2].value.indicators
          : [],
      inflation:
        results[3].status === "fulfilled" &&
        results[3].value.status === "available"
          ? results[3].value.inflation_rate
          : null,
    });

    setLastUpdated(new Date());
    setLoading(false);
  }, []);

  useEffect(() => {
    loadInsights();

    const timer = window.setInterval(loadInsights, 300000);

    return () => window.clearInterval(timer);
  }, [loadInsights]);

  const goldTrend = calculateTrend(data.gold);
  const dxyTrend = calculateTrend(data.dxy);

  const tenYear = findIndicator(data.indicators, "us_10y_yield");
  const fedRate = findIndicator(data.indicators, "fed_funds_rate");
  const unemployment = findIndicator(data.indicators, "unemployment_rate");

  let score = 0;
  let availableSignals = 0;

  if (goldTrend.direction !== "unavailable") {
    availableSignals++;
    if (goldTrend.direction === "up") score++;
    if (goldTrend.direction === "down") score--;
  }

  if (dxyTrend.direction !== "unavailable") {
    availableSignals++;
    if (dxyTrend.direction === "down") score++;
    if (dxyTrend.direction === "up") score--;
  }

  if (tenYear?.change !== null && tenYear?.change !== undefined) {
    availableSignals++;
    if (tenYear.change < -0.03) score++;
    if (tenYear.change > 0.03) score--;
  }

  if (fedRate?.change !== null && fedRate?.change !== undefined) {
    availableSignals++;
    if (fedRate.change < -0.03) score++;
    if (fedRate.change > 0.03) score--;
  }

  const outlook =
    availableSignals < 2
      ? "Insufficient Data"
      : score >= 2
        ? "Bullish for Gold"
        : score <= -2
          ? "Bearish for Gold"
          : "Mixed Outlook";

  const outlookColor =
    outlook === "Bullish for Gold"
      ? "text-emerald-400"
      : outlook === "Bearish for Gold"
        ? "text-red-400"
        : "text-amber-400";

  const goldDescription =
    goldTrend.direction === "unavailable"
      ? "Gold candle data unavailable"
      : goldTrend.direction === "up"
        ? "Gold has moved upward during the available period"
        : goldTrend.direction === "down"
          ? "Gold has moved downward during the available period"
          : "Gold has remained relatively stable";

  const dxyDescription =
    dxyTrend.direction === "unavailable"
      ? "Dollar Index data unavailable"
      : dxyTrend.direction === "up"
        ? "The dollar has strengthened during the available period"
        : dxyTrend.direction === "down"
          ? "The dollar has weakened during the available period"
          : "The Dollar Index has remained relatively stable";

  const yieldDescription =
    !tenYear
      ? "10-Year Treasury yield data unavailable"
      : tenYear.change !== null && tenYear.change > 0.03
        ? "Nominal Treasury yields have increased since the previous observation"
        : tenYear.change !== null && tenYear.change < -0.03
          ? "Nominal Treasury yields have decreased since the previous observation"
          : "Nominal Treasury yields show little change";

  const reasons = [
    goldDescription,
    dxyDescription,
    yieldDescription,
  ];

  return (
    <section className="mt-8 rounded-xl border border-slate-800 bg-[#101A2A] p-5 md:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="rounded-lg bg-purple-500/10 p-3 text-purple-400">
            <BrainCircuit size={23} />
          </div>

          <div>
            <h3 className="font-semibold text-white">
              AI Market Insights
            </h3>
            <p className="mt-1 text-xs text-slate-500">
              Rule-based analysis of live markets and economic data
            </p>
          </div>
        </div>

        <button
          onClick={loadInsights}
          disabled={loading}
          className="flex items-center gap-2 rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300 hover:bg-slate-800 disabled:opacity-50"
        >
          <RefreshCw size={14} className={loading ? "animate-spin" : ""} />
          Refresh
        </button>
      </div>

      <div className="mt-6 rounded-xl border border-slate-700 bg-slate-900/50 p-5">
        <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
          Overall Market Outlook
        </p>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <h2 className={`text-2xl font-bold ${outlookColor}`}>
            {loading && availableSignals < 2
              ? "Analyzing..."
              : outlook}
          </h2>

          <span className="rounded-md bg-slate-800 px-3 py-1 text-xs text-slate-400">
            {availableSignals} signals available
          </span>
        </div>

        <p className="mt-3 text-sm leading-6 text-slate-400">
          {availableSignals < 2
            ? "More market data is needed before generating an outlook."
            : outlook === "Bullish for Gold"
              ? "The available signals currently lean in favor of Gold."
              : outlook === "Bearish for Gold"
                ? "The available signals currently indicate pressure on Gold."
                : "The available signals are mixed or do not show a strong directional bias."}
        </p>
      </div>

      <div className="mt-6">
        <h4 className="mb-3 text-sm font-semibold text-white">
          Market Signals
        </h4>

        <div className="grid gap-3 md:grid-cols-3">
          <div className="rounded-lg border border-slate-800 p-4">
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-400">Gold Trend</span>
              <TrendIcon direction={goldTrend.direction} />
            </div>

            <p className="mt-3 text-lg font-semibold text-white">
              {goldTrend.direction === "unavailable"
                ? "Unavailable"
                : goldTrend.direction.toUpperCase()}
            </p>

            <p className="mt-1 text-xs text-slate-500">
              {goldTrend.change !== null
                ? `${goldTrend.change >= 0 ? "+" : ""}${goldTrend.change.toFixed(3)}% over available candles`
                : "Waiting for candle data"}
            </p>
          </div>

          <div className="rounded-lg border border-slate-800 p-4">
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-400">DXY Trend</span>
              <TrendIcon direction={dxyTrend.direction} />
            </div>

            <p className="mt-3 text-lg font-semibold text-white">
              {dxyTrend.direction === "unavailable"
                ? "Unavailable"
                : dxyTrend.direction.toUpperCase()}
            </p>

            <p className="mt-1 text-xs text-slate-500">
              {dxyTrend.change !== null
                ? `${dxyTrend.change >= 0 ? "+" : ""}${dxyTrend.change.toFixed(3)}% over available candles`
                : "Waiting for candle data"}
            </p>
          </div>

          <div className="rounded-lg border border-slate-800 p-4">
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-400">10Y Treasury Yield</span>
              <Activity size={17} className="text-blue-400" />
            </div>

            <p className="mt-3 text-lg font-semibold text-white">
              {formatValue(tenYear)}
            </p>

            <p className="mt-1 text-xs text-slate-500">
              {yieldDescription}
            </p>
          </div>
        </div>
      </div>

      <div className="mt-6">
        <h4 className="mb-3 text-sm font-semibold text-white">
          Economic Environment
        </h4>

        <div className="grid gap-3 sm:grid-cols-3">
          <div className="rounded-lg bg-slate-800/50 p-4">
            <p className="text-xs text-slate-500">CPI Inflation (YoY)</p>
            <p className="mt-2 text-lg font-semibold text-white">
              {data.inflation !== null
                ? `${data.inflation.toFixed(2)}%`
                : "Unavailable"}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Latest available 12-month comparison
            </p>
          </div>

          <div className="rounded-lg bg-slate-800/50 p-4">
            <p className="text-xs text-slate-500">Federal Funds Rate</p>
            <p className="mt-2 text-lg font-semibold text-white">
              {formatValue(fedRate)}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Effective federal funds rate
            </p>
          </div>

          <div className="rounded-lg bg-slate-800/50 p-4">
            <p className="text-xs text-slate-500">Unemployment Rate</p>
            <p className="mt-2 text-lg font-semibold text-white">
              {formatValue(unemployment)}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Latest available FRED observation
            </p>
          </div>
        </div>
      </div>

      <div className="mt-6 border-t border-slate-800 pt-5">
        <h4 className="mb-3 text-sm font-semibold text-white">
          Analysis
        </h4>

        <div className="space-y-3">
          {reasons.map((reason, index) => (
            <div key={index} className="flex gap-3">
              <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-purple-400" />
              <p className="text-sm leading-6 text-slate-400">
                {reason}
              </p>
            </div>
          ))}
        </div>
      </div>

      <div className="mt-5 flex flex-wrap justify-between gap-2 border-t border-slate-800 pt-4 text-xs text-slate-500">
        <span>Method: Rule-based heuristic analysis</span>
        <span>
          {lastUpdated
            ? `Updated ${lastUpdated.toLocaleTimeString()}`
            : "Waiting for data"}
        </span>
      </div>

      <p className="mt-3 text-xs leading-5 text-slate-600">
        Educational market analysis, not a price forecast or trading signal.
        Treasury yields shown are nominal yields; real yields are not calculated
        here. Economic indicators may have delayed release dates.
      </p>
    </section>
  );
}

export default App;
