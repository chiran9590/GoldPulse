import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  TrendingUp,
  BriefcaseBusiness,
  Landmark,
  Search,
  RefreshCw,
} from "lucide-react";
import {
  getEconomicIndicators,
  getEconomicHistory,
  getCpiInflation,
  type EconomicIndicator,
  type EconomicHistoryResponse,
  type CpiInflationResponse,
} from "../services/marketApi";
import EconomicHistoryChart from "../components/charts/EconomicHistoryChart";

const indicators = [
  {
    name: "Non-Farm Payrolls",
    category: "Employment",
    currency: "USD",
    importance: "Very High",
    gold: "Stronger employment can pressure gold through rate expectations",
    dollar: "Stronger employment can support the dollar",
  },
  {
    name: "Unemployment Rate",
    category: "Employment",
    currency: "USD",
    importance: "Very High",
    gold: "Higher unemployment can support gold",
    dollar: "Higher unemployment can pressure the dollar",
  },
  {
    name: "Average Hourly Earnings m/m",
    category: "Inflation",
    currency: "USD",
    importance: "High",
    gold: "Depends on inflation and rate expectations",
    dollar: "Depends on Federal Reserve expectations",
  },
  {
    name: "Employment Change",
    category: "Employment",
    currency: "CAD",
    importance: "Low",
    gold: "Indirect influence",
    dollar: "Indirect influence",
  },
  {
    name: "Unemployment Rate",
    category: "Employment",
    currency: "CAD",
    importance: "Low",
    gold: "Indirect influence",
    dollar: "Indirect influence",
  },
  {
    name: "Federal Funds Rate",
    category: "Interest Rates",
    currency: "USD",
    importance: "Very High",
    gold: "Higher rates can pressure gold",
    dollar: "Higher rates can support dollar",
  },
  {
    name: "US CPI",
    category: "Inflation",
    currency: "USD",
    importance: "Very High",
    gold: "Depends on inflation and rate expectations",
    dollar: "Depends on rate expectations",
  },
  {
    name: "US 10-Year Treasury Yield",
    category: "Bond Market",
    currency: "USD",
    importance: "High",
    gold: "Rising real yields can pressure gold",
    dollar: "Can influence dollar demand",
  },
  {
    name: "VIX Index",
    category: "Market Sentiment",
    currency: "Global",
    importance: "Medium",
    gold: "Can support safe-haven demand",
    dollar: "Can support safe-haven demand",
  },
  {
    name: "Geopolitical Events",
    category: "Global Events",
    currency: "Global",
    importance: "High",
    gold: "Can increase safe-haven demand",
    dollar: "Depends on risk conditions",
  },
];

const categories = [
  "All",
  "Employment",
  "Inflation",
  "Interest Rates",
  "Bond Market",
  "Market Sentiment",
  "Global Events",
];

const liveKeys: Record<string, string> = {
  "Non-Farm Payrolls": "nonfarm_payrolls",
  "Unemployment Rate": "unemployment_rate",
  "Federal Funds Rate": "fed_funds_rate",
  "US CPI": "us_cpi",
  "US 10-Year Treasury Yield": "us_10y_yield",
};

function formatValue(item: EconomicIndicator) {
  if (item.value === null) return "Unavailable";

  if (item.key === "nonfarm_payrolls") {
    return `${(item.value / 1000).toFixed(3)} million`;
  }

  if (item.key === "us_cpi") {
    return item.value.toFixed(3);
  }

  return `${item.value.toFixed(2)}${item.unit === "%" ? "%" : ""}`;
}

function formatChange(item: EconomicIndicator) {
  if (item.change === null) return "—";

  const value = item.change;
  const sign = value > 0 ? "+" : "";

  if (item.key === "nonfarm_payrolls") {
    return `${sign}${value.toFixed(0)} thousand`;
  }

  return `${sign}${value.toFixed(3)}${item.unit === "%" ? " pp" : ""}`;
}

function formatDate(date: string | null) {
  if (!date) return "Date unavailable";

  return new Date(`${date}T00:00:00`).toLocaleDateString(
    "en-IN",
    {
      day: "2-digit",
      month: "short",
      year: "numeric",
    }
  );
}

export default function EconomicFactors() {
  const [selected, setSelected] = useState("All");
  const [search, setSearch] = useState("");
  const [liveData, setLiveData] = useState<EconomicIndicator[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [selectedHistory, setSelectedHistory] =
    useState("fed_funds_rate");

  const [historyData, setHistoryData] =
    useState<EconomicHistoryResponse | null>(null);

  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState("");

  const [inflationData, setInflationData] =
    useState<CpiInflationResponse | null>(null);

  const [inflationLoading, setInflationLoading] = useState(true);
  const [inflationError, setInflationError] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const response = await getEconomicIndicators();
      setLiveData(response.indicators);
    } catch {
      setError("Unable to load economic data. Check your backend connection.");
    } finally {
      setLoading(false);
    }
  }, []);

  const loadInflation = useCallback(async () => {
    setInflationLoading(true);
    setInflationError("");

    try {
      const response = await getCpiInflation();
      setInflationData(response);
    } catch {
      setInflationError("Unable to load CPI inflation data.");
      setInflationData(null);
    } finally {
      setInflationLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
    const interval = window.setInterval(loadData, 5 * 60 * 1000);

    return () => window.clearInterval(interval);
  }, [loadData]);

  useEffect(() => {
    loadInflation();

    const interval = window.setInterval(
      loadInflation,
      5 * 60 * 1000
    );

    return () => window.clearInterval(interval);
  }, [loadInflation]);

  useEffect(() => {
    let cancelled = false;

    const loadHistory = async () => {
      setHistoryLoading(true);
      setHistoryError("");

      try {
        const response = await getEconomicHistory(
          selectedHistory,
          120
        );

        if (!cancelled) {
          setHistoryData(response);
        }
      } catch {
        if (!cancelled) {
          setHistoryError("Unable to load historical data.");
          setHistoryData(null);
        }
      } finally {
        if (!cancelled) {
          setHistoryLoading(false);
        }
      }
    };

    loadHistory();

    return () => {
      cancelled = true;
    };
  }, [selectedHistory]);

  const liveMap = new Map(
    liveData.map((item) => [item.key, item])
  );

  const filtered = indicators.filter((item) => {
    const matchesCategory =
      selected === "All" || item.category === selected;

    const matchesSearch =
      item.name.toLowerCase().includes(search.toLowerCase());

    return matchesCategory && matchesSearch;
  });

  const liveIndicators = liveData.filter(
    (item) => item.status === "available"
  );

  return (
    <div className="space-y-6">
      <div>
        <p className="text-sm text-slate-500">
          Market Intelligence / Economic Factors
        </p>
        <h1 className="mt-2 text-2xl font-bold text-white">
          Economic Factors
        </h1>
        <p className="mt-2 text-sm text-slate-400">
          Monitor macroeconomic events influencing Gold and DXY.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[
          { title: "Interest Rates", icon: Landmark },
          { title: "Employment", icon: BriefcaseBusiness },
          { title: "Inflation", icon: TrendingUp },
          { title: "Market Sentiment", icon: Activity },
        ].map((item) => {
          const Icon = item.icon;

          return (
            <div
              key={item.title}
              className="rounded-xl border border-slate-800 bg-[#101A2A] p-5"
            >
              <Icon className="text-emerald-400" size={23} />
              <h3 className="mt-4 font-semibold text-white">
                {item.title}
              </h3>
              <p className="mt-2 text-xs text-slate-500">
                Indicator monitoring
              </p>
            </div>
          );
        })}
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-semibold text-white">
              Live Economic Data
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              {liveIndicators.length} of 5 indicators available · FRED
            </p>
          </div>

          <button
            onClick={loadData}
            disabled={loading}
            className="flex items-center gap-2 rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300 hover:bg-slate-800 disabled:opacity-50"
          >
            <RefreshCw
              size={14}
              className={loading ? "animate-spin" : ""}
            />
            Refresh
          </button>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-400">
            {error}
          </div>
        )}

        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {[
            "Federal Funds Rate",
            "US CPI",
            "Unemployment Rate",
            "Non-Farm Payrolls",
            "US 10-Year Treasury Yield",
          ].map((name) => {
            const key = liveKeys[name];
            const item = liveMap.get(key);

            return (
              <div
                key={name}
                className="rounded-xl border border-slate-800 bg-[#0B1422] p-4"
              >
                <p className="text-xs text-slate-400">{name}</p>

                <p className="mt-3 text-2xl font-bold text-white">
                  {loading && !item
                    ? "Loading..."
                    : item
                      ? formatValue(item)
                      : "Unavailable"}
                </p>

                <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs text-slate-500">
                    Change: {item ? formatChange(item) : "—"}
                  </span>

                  <span
                    className={`text-xs ${
                      item?.status === "available"
                        ? "text-emerald-400"
                        : "text-amber-400"
                    }`}
                  >
                    {item?.status === "available"
                      ? "Available"
                      : "No data"}
                  </span>
                </div>

                <p className="mt-2 text-xs text-slate-500">
                  Observation: {formatDate(item?.observation_date ?? null)}
                </p>
              </div>
            );
          })}
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs text-slate-400">
              US CONSUMER PRICE INDEX
            </p>
            <h2 className="mt-2 font-semibold text-white">
              Year-over-Year Inflation
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Calculated using matching monthly CPI observations from FRED
            </p>
          </div>

          <TrendingUp className="text-emerald-400" size={26} />
        </div>

        {inflationLoading ? (
          <p className="mt-5 text-sm text-slate-400">
            Loading inflation data...
          </p>
        ) : inflationError ? (
          <p className="mt-5 text-sm text-red-400">
            {inflationError}
          </p>
        ) : inflationData?.status === "available" ? (
          <>
            <p className="mt-5 text-4xl font-bold text-emerald-400">
              {inflationData.inflation_rate?.toFixed(2)}%
            </p>

            <p className="mt-2 text-xs text-slate-400">
              Year-over-year CPI inflation
            </p>

            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <div className="rounded-lg bg-[#0B1422] p-3">
                <p className="text-xs text-slate-500">
                  Latest CPI
                </p>
                <p className="mt-1 font-semibold text-white">
                  {inflationData.current_cpi?.toFixed(3)}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {formatDate(inflationData.current_date)}
                </p>
              </div>

              <div className="rounded-lg bg-[#0B1422] p-3">
                <p className="text-xs text-slate-500">
                  CPI 12 Months Earlier
                </p>
                <p className="mt-1 font-semibold text-white">
                  {inflationData.previous_cpi?.toFixed(3)}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {formatDate(inflationData.comparison_date)}
                </p>
              </div>
            </div>
          </>
        ) : (
          <p className="mt-5 text-sm text-amber-400">
            CPI inflation data is currently unavailable.
          </p>
        )}

        <p className="mt-4 text-xs text-slate-500">
          Source: FRED · Monthly observations · Not real-time data
        </p>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-semibold text-white">
              Historical Economic Trends
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Analyze historical macroeconomic movements
            </p>
          </div>

          <select
            value={selectedHistory}
            onChange={(e) => setSelectedHistory(e.target.value)}
            className="rounded-lg border border-slate-700 bg-[#0B1422] px-3 py-2 text-sm text-white outline-none"
          >
            <option value="fed_funds_rate">Federal Funds Rate</option>
            <option value="us_cpi">US CPI</option>
            <option value="unemployment_rate">Unemployment Rate</option>
            <option value="nonfarm_payrolls">Non-Farm Payrolls</option>
            <option value="us_10y_yield">US 10-Year Treasury Yield</option>
          </select>
        </div>

        {historyLoading ? (
          <p className="py-12 text-center text-sm text-slate-400">
            Loading historical observations...
          </p>
        ) : historyError ? (
          <p className="py-12 text-center text-sm text-red-400">
            {historyError}
          </p>
        ) : historyData ? (
          <EconomicHistoryChart
            title={historyData.name}
            unit={historyData.unit}
            data={historyData.observations}
          />
        ) : null}
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-semibold text-white">
              Economic Indicator Database
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              {filtered.length} indicators displayed
            </p>
          </div>

          <div className="flex items-center gap-2 rounded-lg border border-slate-700 px-3 py-2">
            <Search size={16} className="text-slate-500" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search indicators..."
              className="w-40 bg-transparent text-sm text-white outline-none"
            />
          </div>
        </div>

        <div className="mb-5 flex flex-wrap gap-2">
          {categories.map((category) => (
            <button
              key={category}
              onClick={() => setSelected(category)}
              className={`rounded-lg px-3 py-2 text-xs transition ${
                selected === category
                  ? "bg-emerald-500 text-slate-950"
                  : "bg-slate-800 text-slate-400 hover:text-white"
              }`}
            >
              {category}
            </button>
          ))}
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[850px] text-left text-sm">
            <thead className="text-xs text-slate-500">
              <tr>
                <th className="px-4 py-4">INDICATOR</th>
                <th className="px-4 py-4">CATEGORY</th>
                <th className="px-4 py-4">CURRENCY</th>
                <th className="px-4 py-4">IMPORTANCE</th>
                <th className="px-4 py-4">GOLD IMPACT</th>
                <th className="px-4 py-4">DXY IMPACT</th>
              </tr>
            </thead>

            <tbody>
              {filtered.map((item) => (
                <tr
                  key={item.name + item.currency}
                  className="border-t border-slate-800 hover:bg-slate-800/30"
                >
                  <td className="px-4 py-4 font-medium text-white">
                    {item.name}
                  </td>
                  <td className="px-4 py-4 text-slate-400">
                    {item.category}
                  </td>
                  <td className="px-4 py-4 text-slate-400">
                    {item.currency}
                  </td>
                  <td className="px-4 py-4 text-amber-400">
                    {item.importance}
                  </td>
                  <td className="max-w-56 px-4 py-4 text-slate-400">
                    {item.gold}
                  </td>
                  <td className="max-w-56 px-4 py-4 text-slate-400">
                    {item.dollar}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {filtered.length === 0 && (
            <p className="py-8 text-center text-sm text-slate-500">
              No indicators found.
            </p>
          )}
        </div>

        <p className="mt-4 text-xs text-slate-500">
          Economic observations are published at different frequencies.
          Market relationships are general tendencies, not guaranteed reactions.
        </p>
      </div>
    </div>
  );
}
