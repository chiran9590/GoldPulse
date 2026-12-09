
import { useEffect, useRef } from "react";
import {
  createChart,
  CandlestickSeries,
  ColorType,
  type UTCTimestamp,
} from "lightweight-charts";

type Candle = {
  time: UTCTimestamp;
  open: number;
  high: number;
  low: number;
  close: number;
};

type MarketChartProps = {
  symbol: string;
  title: string;
  color: string;
  data: Candle[];
  statusLabel?: string;
  description?: string;
};

export default function MarketChart({
  symbol,
  title,
  color,
  data,
  statusLabel = "DEMO DATA",
  description = "Illustrative data only.",
}: MarketChartProps) {
  const chartContainer = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!chartContainer.current) return;

    const container = chartContainer.current;

    const chart = createChart(container, {
      width: container.clientWidth,
      height: 280,
      layout: {
        background: {
          type: ColorType.Solid,
          color: "#101A2A",
        },
        textColor: "#94a3b8",
        fontFamily: "Inter, sans-serif",
      },
      grid: {
        vertLines: { color: "#1e293b" },
        horzLines: { color: "#1e293b" },
      },
      rightPriceScale: {
        borderColor: "#334155",
      },
      timeScale: {
        borderColor: "#334155",
        timeVisible: true,
      },
    });

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: "#22c55e",
      downColor: "#ef4444",
      borderVisible: false,
      wickUpColor: "#22c55e",
      wickDownColor: "#ef4444",
    });

    candleSeries.setData(data);
    chart.timeScale().fitContent();

    const resizeObserver = new ResizeObserver(() => {
      chart.applyOptions({
        width: container.clientWidth,
      });
    });

    resizeObserver.observe(container);

    return () => {
      resizeObserver.disconnect();
      chart.remove();
    };
  }, [data]);

  return (
    <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
      <div className="mb-5 flex items-center justify-between">
        <div>
          <h3 className="font-semibold text-white">{title}</h3>
          <p className="mt-1 text-xs text-slate-500">{symbol}</p>
        </div>

        <span
          className="rounded-md px-3 py-1 text-xs"
          style={{
            backgroundColor: `${color}20`,
            color,
          }}
        >
          {statusLabel}
        </span>
      </div>

      <div ref={chartContainer} className="w-full" />

      <p className="mt-3 text-xs text-slate-500">
        {description}
      </p>
    </div>
  );
}
