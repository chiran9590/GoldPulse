
import { useEffect, useRef } from "react";
import {
  createChart,
  LineSeries,
  ColorType,
  type Time,
} from "lightweight-charts";
import type { EconomicObservation } from "../../services/marketApi";

type Props = {
  title: string;
  unit: string;
  data: EconomicObservation[];
};

export default function EconomicHistoryChart({
  title,
  unit,
  data,
}: Props) {
  const chartRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const container = chartRef.current;
    if (!container || data.length === 0) return;

    const chart = createChart(container, {
      width: container.clientWidth,
      height: 320,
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
        timeVisible: false,
      },
      localization: {
        priceFormatter: (price: number) =>
          `${price.toFixed(2)}${unit === "%" ? "%" : ""}`,
      },
    });

    const series = chart.addSeries(LineSeries, {
      color: "#34d399",
      lineWidth: 2,
      priceLineVisible: true,
      lastValueVisible: true,
    });

    series.setData(
      data.map((point) => ({
        time: point.time as Time,
        value: point.value,
      }))
    );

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
  }, [data, unit]);

  return (
    <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
      <div className="mb-4">
        <h2 className="font-semibold text-white">{title}</h2>
        <p className="mt-1 text-xs text-slate-500">
          Historical observations · FRED · {data.length} data points
        </p>
      </div>

      {data.length > 0 ? (
        <div ref={chartRef} className="w-full" />
      ) : (
        <p className="py-12 text-center text-sm text-slate-500">
          No historical observations available.
        </p>
      )}
    </div>
  );
}
