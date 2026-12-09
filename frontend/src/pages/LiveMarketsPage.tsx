
import LiveMarkets from "../components/charts/LiveMarkets";

export default function LiveMarketsPage() {
  return (
    <div>
      <h1 className="text-2xl font-bold text-white">
        Live Markets
      </h1>
      <p className="mt-2 text-sm text-slate-400">
        Monitor XAU/USD and DXY market movements.
      </p>

      <LiveMarkets />
    </div>
  );
}
