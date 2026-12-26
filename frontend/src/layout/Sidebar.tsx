
import { NavLink } from "react-router-dom";
import {
  Activity,
  LayoutDashboard,
  CandlestickChart,
  Newspaper,
  Sparkles,
  BrainCircuit,
  History,
  ChartCandlestick,
  Settings,
} from "lucide-react";

const navigation = [
  { name: "Overview", path: "/", icon: LayoutDashboard },
  { name: "Live Markets", path: "/markets", icon: CandlestickChart },
  { name: "Economic Factors", path: "/factors", icon: Activity },
  { name: "Global News", path: "/news", icon: Newspaper },
  { name: "AI Market Insights", path: "/insights", icon: Sparkles },
  { name: "AI Predictions", path: "/predictions", icon: BrainCircuit },
  { name: "Historical Patterns", path: "/patterns", icon: History },
  { name: "XAUUSD", path: "/xauusd", icon: ChartCandlestick },
];

export default function Sidebar() {
  return (
    <aside className="flex min-h-screen w-64 shrink-0 flex-col border-r border-slate-800 bg-[#0B1220] p-5">
      <div className="mb-10 flex items-center gap-3">
        <div className="rounded-xl bg-emerald-500 p-2">
          <Activity size={23} className="text-slate-950" />
        </div>
        <div>
          <h1 className="text-xl font-bold text-white">GoldPulse</h1>
          <p className="text-xs text-slate-500">Market Intelligence</p>
        </div>
      </div>

      <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-slate-500">
        Workspace
      </p>

      <nav className="space-y-2">
        {navigation.map((item) => {
          const Icon = item.icon;

          return (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === "/"}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-3 text-sm transition ${
                  isActive
                    ? "bg-emerald-500/10 text-emerald-400"
                    : "text-slate-400 hover:bg-slate-800 hover:text-white"
                }`
              }
            >
              <Icon size={19} />
              {item.name}
            </NavLink>
          );
        })}
      </nav>

      <div className="mt-auto border-t border-slate-800 pt-5">
        <button className="flex w-full items-center gap-3 rounded-lg px-3 py-3 text-sm text-slate-400">
          <Settings size={19} />
          Settings
        </button>

        <div className="mt-5 rounded-xl bg-slate-800/60 p-3">
          <p className="text-sm font-medium text-white">GoldPulse</p>
          <p className="mt-1 text-xs text-slate-500">
            Development version 1.0
          </p>
        </div>
      </div>
    </aside>
  );
}
