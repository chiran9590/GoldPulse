import { useState } from "react";
import { RefreshCw } from "lucide-react";
import LiveMarkets from "../components/charts/LiveMarkets";

export default function LiveMarketsPage() {
  const [refreshKey, setRefreshKey] = useState(0);
  const [refreshing, setRefreshing] = useState(false);

  const handleRefresh = () => {
    setRefreshing(true);
    setRefreshKey((prev) => prev + 1);
    setTimeout(() => setRefreshing(false), 1000);
  };

  return (
    <div>
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-white">
            Live Markets
          </h1>
          <p className="mt-2 text-sm text-slate-400">
            Monitor GC=F Gold Futures and DXY market movements.
          </p>
        </div>

        <button
          onClick={handleRefresh}
          disabled={refreshing}
          className="flex items-center justify-center gap-2 rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 transition hover:bg-slate-800 disabled:opacity-50"
        >
          <RefreshCw
            size={16}
            className={refreshing ? "animate-spin" : ""}
          />
          Refresh
        </button>
      </div>

      <div className="mt-6">
        <LiveMarkets key={refreshKey} />
      </div>
    </div>
  );
}
