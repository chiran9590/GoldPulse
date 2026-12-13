
import { useEffect, useState } from "react";
import {
  Bell,
  Search,
  Globe2,
  Zap,
  Clock3,
  BrainCircuit,
} from "lucide-react";

import LiveMarkets from "../components/charts/LiveMarkets";
import {
  getGoldSpot,
  getDXYSpot,
  type GoldSpot,
} from "../services/marketApi";

function App() {
  const [goldSpot, setGoldSpot] = useState<GoldSpot | null>(null);
  const [goldError, setGoldError] = useState(false);

  const [dxySpot, setDxySpot] = useState<
    Awaited<ReturnType<typeof getDXYSpot>> | null
  >(null);
  const [dxyError, setDxyError] = useState(false);

  useEffect(() => {
    let active = true;

    const loadGoldSpot = async () => {
      try {
        const data = await getGoldSpot();

        if (active) {
          setGoldSpot(data);
          setGoldError(false);
        }
      } catch {
        if (active) setGoldError(true);
      }
    };

    const loadDXYSpot = async () => {
      try {
        const data = await getDXYSpot();

        if (active) {
          setDxySpot(data);
          setDxyError(false);
        }
      } catch {
        if (active) setDxyError(true);
      }
    };

    loadGoldSpot();
    loadDXYSpot();

    const timer = window.setInterval(() => {
      loadGoldSpot();
      loadDXYSpot();
    }, 60000);

    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  return (
    <main className="min-w-0 flex-1 p-5 md:p-8">

          {/* Header */}
          <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
            <div>
              <p className="text-sm text-slate-500">
                Monday, December 7, 2026
              </p>
              <h2 className="mt-1 text-2xl font-bold text-white md:text-3xl">
                Market Overview
              </h2>
              <p className="mt-1 text-sm text-slate-400">
                Global gold and dollar market intelligence
              </p>
            </div>

            <div className="flex items-center gap-3">
              <button className="rounded-lg border border-slate-700 p-2.5 text-slate-400 hover:text-white">
                <Search size={19} />
              </button>
              <button className="rounded-lg border border-slate-700 p-2.5 text-slate-400 hover:text-white">
                <Bell size={19} />
              </button>
              <div className="flex h-10 w-10 items-center justify-center rounded-full bg-emerald-500/20 font-bold text-emerald-400">
                GP
              </div>
            </div>
          </header>

          {/* Status */}
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-[#101A2A] px-4 py-3">
            <div className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-amber-400" />
              <span className="text-sm text-slate-300">
                {`Gold: ${
                  goldSpot ? "Connected" : goldError ? "Unavailable" : "Loading"
                } · DXY: ${
                  dxySpot ? "Connected" : dxyError ? "Unavailable" : "Loading"
                }`}
              </span>
            </div>
            <span className="text-xs text-slate-500">
              Gold: Yahoo Finance (GC=F) · DXY: Yahoo Finance
            </span>
          </div>

          {/* Market Cards */}
          <section>
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-semibold text-white">
                Market Snapshot
              </h3>
              <span className="text-xs text-slate-500">
                Market data feeds
              </span>
            </div>

            <div className="grid gap-4 md:grid-cols-2">

              {/* Gold */}
              <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="rounded-lg bg-amber-500/10 p-3 text-amber-400">
                      <Zap size={22} />
                    </div>
                    <div>
                      <h4 className="font-semibold text-white">COMEX Gold Futures</h4>
                      <p className="text-xs text-slate-500">GC=F · Gold Futures</p>
                    </div>
                  </div>
                  <span className="rounded-md bg-slate-700/60 px-2 py-1 text-xs text-slate-400">
                    {goldSpot ? "Connected" : goldError ? "Unavailable" : "Loading"}
                  </span>
                </div>
                <div className="mt-7">
                  <p className="text-sm text-slate-500">Latest price</p>
                  <p className="mt-1 text-3xl font-bold text-white">
                    {goldSpot
                      ? `$${goldSpot.price.toLocaleString("en-US", {
                          minimumFractionDigits: 2,
                          maximumFractionDigits: 2,
                        })}`
                      : goldError
                        ? "Unavailable"
                        : "Loading..."}
                  </p>
                  <p className="mt-2 text-xs text-slate-500">
                    {goldSpot
                      ? `Source: ${goldSpot.source} · Updated ${Math.round(
                          goldSpot.data_state.age_seconds
                        )} seconds ago`
                      : goldError
                        ? "Unable to retrieve Gold price"
                        : "Fetching Gold price..."}
                  </p>
                </div>
                <div className="mt-6 flex items-center justify-between border-t border-slate-800 pt-4">
                  <span className="text-xs text-slate-500">Market trend</span>
                  <span className="text-sm text-slate-400">Not available</span>
                </div>
              </div>

              {/* DXY */}
              <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="rounded-lg bg-blue-500/10 p-3 text-blue-400">
                      <Globe2 size={22} />
                    </div>
                    <div>
                      <h4 className="font-semibold text-white">US Dollar Index</h4>
                      <p className="text-xs text-slate-500">
                        DXY · Dollar Strength
                      </p>
                    </div>
                  </div>

                  <span className="rounded-md bg-slate-700/60 px-2 py-1 text-xs text-slate-400">
                    {dxySpot
                      ? dxySpot.data_state.status === "fresh"
                        ? "Connected"
                        : "Delayed"
                      : dxyError
                        ? "Unavailable"
                        : "Loading"}
                  </span>
                </div>

                <div className="mt-7">
                  <p className="text-sm text-slate-500">Latest index value</p>

                  <p className="mt-1 text-3xl font-bold text-white">
                    {dxySpot
                      ? dxySpot.price.toFixed(3)
                      : dxyError
                        ? "Unavailable"
                        : "Loading..."}
                  </p>

                  <p className="mt-2 text-xs text-slate-500">
                    {dxySpot
                      ? `Source: ${dxySpot.source} · Updated ${Math.round(
                          dxySpot.data_state.age_seconds
                        )} seconds ago`
                      : dxyError
                        ? "Unable to retrieve DXY price"
                        : "Fetching DXY price..."}
                  </p>
                </div>

                <div className="mt-6 flex items-center justify-between border-t border-slate-800 pt-4">
                  <span className="text-xs text-slate-500">Dollar strength</span>
                  <span className="text-sm text-slate-400">
                    {dxySpot ? "Index data available" : "Not available"}
                  </span>
                </div>
              </div>
            </div>
          </section>

          <LiveMarkets />

          {/* Upcoming Events */}
          <section className="mt-8 grid gap-4 xl:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
              <div className="flex items-center gap-2">
                <Clock3 className="text-emerald-400" size={20} />
                <h3 className="font-semibold text-white">Economic Calendar</h3>
              </div>
              <p className="mt-2 text-sm text-slate-500">
                Upcoming economic releases and announcements.
              </p>
              <div className="mt-6 rounded-lg border border-dashed border-slate-700 p-6 text-center">
                <Clock3 className="mx-auto text-slate-500" size={26} />
                <p className="mt-3 text-sm text-slate-400">
                  Economic calendar API not connected
                </p>
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
              <div className="flex items-center gap-2">
                <BrainCircuit className="text-purple-400" size={20} />
                <h3 className="font-semibold text-white">AI Market Predictions</h3>
              </div>
              <p className="mt-2 text-sm text-slate-500">
                Machine learning market direction forecasts.
              </p>
              <div className="mt-6 grid grid-cols-3 gap-2">
                {["1 Hour", "4 Hours", "1 Day"].map((period) => (
                  <div key={period} className="rounded-lg bg-slate-800/70 p-3 text-center">
                    <p className="text-xs text-slate-400">{period}</p>
                    <p className="mt-3 text-sm font-semibold text-slate-300">--</p>
                    <p className="mt-1 text-xs text-slate-500">Not trained</p>
                  </div>
                ))}
              </div>
              <p className="mt-5 text-xs text-slate-500">
                Predictions will be enabled after historical data collection and model training.
              </p>
            </div>
          </section>

          <footer className="mt-10 border-t border-slate-800 py-5 text-center text-xs text-slate-500">
            GoldPulse · Market Intelligence & AI Prediction Platform
          </footer>

        </main>
  );
}

export default App;
