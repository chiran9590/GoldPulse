import MarketInsights from "../components/MarketInsights";

export default function MarketInsightsPage() {
  return (
    <div className="space-y-8">
      <header>
        <p className="text-sm text-emerald-400">GoldPulse Intelligence</p>
        <h1 className="mt-2 text-3xl font-bold text-white">
          AI Market Insights
        </h1>
        <p className="mt-2 text-sm text-slate-400">
          Understand the market forces influencing Gold and the US Dollar.
        </p>
      </header>

      <MarketInsights />
    </div>
  );
}
