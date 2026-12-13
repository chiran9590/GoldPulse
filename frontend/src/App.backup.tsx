
import {
  LayoutDashboard,
  CandlestickChart,
  Activity,
  Newspaper,
  BrainCircuit,
  Database,
  Settings,
  Bell,
  Search,
  Globe2,
  Zap,
  TrendingUp,
  Clock3,
} from "lucide-react";

import LiveMarkets from "./components/charts/LiveMarkets";

const factors = [
  { name: "US Non-Farm Payrolls", category: "Employment", value: "Pending", impact: "High", status: "neutral" },
  { name: "US Unemployment Rate", category: "Employment", value: "4.1%", impact: "High", status: "neutral" },
  { name: "Average Hourly Earnings", category: "Inflation", value: "0.3%", impact: "High", status: "neutral" },
  { name: "Federal Funds Rate", category: "Interest Rate", value: "Monitor", impact: "High", status: "neutral" },
  { name: "US 10-Year Treasury Yield", category: "Bond Market", value: "Monitor", impact: "High", status: "neutral" },
  { name: "US CPI Inflation", category: "Inflation", value: "Monitor", impact: "High", status: "neutral" },
  { name: "VIX Index", category: "Market Sentiment", value: "Monitor", impact: "Medium", status: "neutral" },
  { name: "CAD Employment Change", category: "Employment", value: "Monitor", impact: "Low", status: "neutral" },
];

const navigation = [
  { name: "Overview", icon: LayoutDashboard },
  { name: "Live Markets", icon: CandlestickChart },
  { name: "Economic Factors", icon: Activity },
  { name: "Global News", icon: Newspaper },
  { name: "AI Predictions", icon: BrainCircuit },
  { name: "Model Training", icon: Database },
];

function App() {
  return (
    <div className="min-h-screen bg-[#080D18] text-slate-200">
      <div className="flex min-h-screen">

        {/* Sidebar */}
        <aside className="hidden w-64 shrink-0 border-r border-slate-800 bg-[#0B1220] p-5 lg:flex lg:flex-col">
          <div className="mb-10 flex items-center gap-3">
            <div className="rounded-xl bg-emerald-500 p-2">
              <Activity size={23} className="text-slate-950" />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-wide text-white">
                GoldPulse
              </h1>
              <p className="text-xs text-slate-500">
                Market Intelligence
              </p>
            </div>
          </div>

          <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-slate-500">
            Workspace
          </p>

          <nav className="space-y-2">
            {navigation.map((item, index) => {
              const Icon = item.icon;

              return (
                <button
                  key={item.name}
                  className={`flex w-full items-center gap-3 rounded-lg px-3 py-3 text-left text-sm transition ${
                    index === 0
                      ? "bg-emerald-500/10 text-emerald-400"
                      : "text-slate-400 hover:bg-slate-800 hover:text-white"
                  }`}
                >
                  <Icon size={19} />
                  {item.name}
                </button>
              );
            })}
          </nav>

          <div className="mt-auto border-t border-slate-800 pt-5">
            <button className="flex w-full items-center gap-3 rounded-lg px-3 py-3 text-sm text-slate-400 hover:bg-slate-800">
              <Settings size={19} />
              Settings
            </button>
            <div className="mt-5 rounded-xl bg-slate-800/60 p-3">
              <p className="text-sm font-medium text-white">
                GoldPulse
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Development version 1.0
              </p>
            </div>
          </div>
        </aside>

        {/* Main Content */}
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
                Development mode – Live market feeds not connected
              </span>
            </div>
            <span className="text-xs text-slate-500">
              Waiting for data integration
            </span>
          </div>

          {/* Market Cards */}
          <section>
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-semibold text-white">
                Market Snapshot
              </h3>
              <span className="text-xs text-slate-500">
                Live feeds to be integrated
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
                      <h4 className="font-semibold text-white">Gold / USD</h4>
                      <p className="text-xs text-slate-500">XAU/USD · Spot Gold</p>
                    </div>
                  </div>
                  <span className="rounded-md bg-slate-700/60 px-2 py-1 text-xs text-slate-400">
                    Awaiting feed
                  </span>
                </div>
                <div className="mt-7">
                  <p className="text-sm text-slate-500">Latest price</p>
                  <p className="mt-1 text-3xl font-bold text-white">--</p>
                  <p className="mt-2 text-xs text-slate-500">
                    Price will appear after API integration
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
                      <p className="text-xs text-slate-500">DXY · Dollar Strength</p>
                    </div>
                  </div>
                  <span className="rounded-md bg-slate-700/60 px-2 py-1 text-xs text-slate-400">
                    Awaiting feed
                  </span>
                </div>
                <div className="mt-7">
                  <p className="text-sm text-slate-500">Latest index value</p>
                  <p className="mt-1 text-3xl font-bold text-white">--</p>
                  <p className="mt-2 text-xs text-slate-500">
                    Index will appear after API integration
                  </p>
                </div>
                <div className="mt-6 flex items-center justify-between border-t border-slate-800 pt-4">
                  <span className="text-xs text-slate-500">Dollar strength</span>
                  <span className="text-sm text-slate-400">Not available</span>
                </div>
              </div>
            </div>
          </section>

          <LiveMarkets />

          {/* Intelligence Cards */}
          <section className="mt-8">
            <h3 className="mb-4 text-lg font-semibold text-white">
              Market Intelligence
            </h3>

            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {[
                { title: "Interest Rates", value: "Monitoring", icon: TrendingUp },
                { title: "Inflation", value: "Monitoring", icon: Activity },
                { title: "Employment", value: "Monitoring", icon: Globe2 },
                { title: "Market Sentiment", value: "Monitoring", icon: BrainCircuit },
              ].map((item) => {
                const Icon = item.icon;
                return (
                  <div key={item.title} className="rounded-xl border border-slate-800 bg-[#101A2A] p-4">
                    <div className="flex items-center justify-between">
                      <p className="text-sm text-slate-400">{item.title}</p>
                      <Icon size={19} className="text-emerald-400" />
                    </div>
                    <p className="mt-5 text-xl font-semibold text-white">{item.value}</p>
                    <p className="mt-1 text-xs text-slate-500">Awaiting data integration</p>
                  </div>
                );
              })}
            </div>
          </section>

          {/* Economic Factors */}
          <section className="mt-8 rounded-xl border border-slate-800 bg-[#101A2A]">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 p-5">
              <div>
                <h3 className="font-semibold text-white">
                  Economic Indicators
                </h3>
                <p className="mt-1 text-xs text-slate-500">
                  Economic factors influencing Gold and DXY
                </p>
              </div>
              <button className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300 hover:bg-slate-800">
                View all indicators
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full min-w-[650px] text-left text-sm">
                <thead className="text-xs text-slate-500">
                  <tr>
                    <th className="px-5 py-4 font-medium">INDICATOR</th>
                    <th className="px-5 py-4 font-medium">CATEGORY</th>
                    <th className="px-5 py-4 font-medium">LATEST VALUE</th>
                    <th className="px-5 py-4 font-medium">IMPORTANCE</th>
                    <th className="px-5 py-4 font-medium">STATUS</th>
                  </tr>
                </thead>
                <tbody>
                  {factors.map((factor) => (
                    <tr key={factor.name} className="border-t border-slate-800/80 hover:bg-slate-800/30">
                      <td className="px-5 py-4 font-medium text-slate-200">{factor.name}</td>
                      <td className="px-5 py-4 text-slate-400">{factor.category}</td>
                      <td className="px-5 py-4 text-slate-400">{factor.value}</td>
                      <td className="px-5 py-4">
                        <span className={`rounded-md px-2 py-1 text-xs ${
                          factor.impact === "High"
                            ? "bg-amber-500/10 text-amber-400"
                            : factor.impact === "Medium"
                            ? "bg-blue-500/10 text-blue-400"
                            : "bg-slate-700 text-slate-400"
                        }`}>
                          {factor.impact}
                        </span>
                      </td>
                      <td className="px-5 py-4 text-slate-500">Awaiting data</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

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
      </div>
    </div>
  );
}

export default App;
