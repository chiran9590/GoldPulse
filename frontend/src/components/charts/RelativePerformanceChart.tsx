
import { useEffect, useRef } from "react";
import {
  createChart,
  LineSeries,
  ColorType,
  type UTCTimestamp,
} from "lightweight-charts";

type Candle = {
  time: UTCTimestamp;
  close: number;
};

type Props = {
  gold: Candle[];
  dxy: Candle[];
};

function normalize(data: Candle[]) {
  const sorted = [...data]
    .filter((item) => Number.isFinite(item.close) && item.close > 0)
    .sort((a, b) => a.time - b.time);

  if (!sorted.length) return [];

  const basePrice = sorted[0].close;

  return sorted.map((item) => ({
    time: item.time,
    value: Number(
      (((item.close - basePrice) / basePrice) * 100).toFixed(3)
    ),
  }));
}

function calculateCorrelation(gold: Candle[], dxy: Candle[]) {
  const goldMap = new Map(
    gold.map((item) => [item.time, item.close])
  );

  const dxyMap = new Map(
    dxy.map((item) => [item.time, item.close])
  );

  const commonTimes = [...goldMap.keys()]
    .filter((time) => dxyMap.has(time))
    .sort((a, b) => a - b);

  if (commonTimes.length < 4) {
    return {
      value: null,
      count: commonTimes.length,
    };
  }

  const goldReturns: number[] = [];
  const dxyReturns: number[] = [];

  for (let i = 1; i < commonTimes.length; i++) {
    const previousTime = commonTimes[i - 1];
    const currentTime = commonTimes[i];

    const previousGold = goldMap.get(previousTime)!;
    const currentGold = goldMap.get(currentTime)!;

    const previousDxy = dxyMap.get(previousTime)!;
    const currentDxy = dxyMap.get(currentTime)!;

    if (
      previousGold <= 0 ||
      previousDxy <= 0 ||
      !Number.isFinite(currentGold) ||
      !Number.isFinite(currentDxy)
    ) {
      continue;
    }

    goldReturns.push(
      (currentGold / previousGold - 1) * 100
    );

    dxyReturns.push(
      (currentDxy / previousDxy - 1) * 100
    );
  }

  if (goldReturns.length < 3) {
    return {
      value: null,
      count: goldReturns.length,
    };
  }

  const meanGold =
    goldReturns.reduce((sum, value) => sum + value, 0) /
    goldReturns.length;

  const meanDxy =
    dxyReturns.reduce((sum, value) => sum + value, 0) /
    dxyReturns.length;

  let covariance = 0;
  let goldVariance = 0;
  let dxyVariance = 0;

  for (let i = 0; i < goldReturns.length; i++) {
    const goldDifference = goldReturns[i] - meanGold;
    const dxyDifference = dxyReturns[i] - meanDxy;

    covariance += goldDifference * dxyDifference;
    goldVariance += goldDifference ** 2;
    dxyVariance += dxyDifference ** 2;
  }

  const denominator = Math.sqrt(goldVariance * dxyVariance);

  if (denominator === 0) {
    return {
      value: null,
      count: goldReturns.length,
    };
  }

  return {
    value: covariance / denominator,
    count: goldReturns.length,
  };
}

function getCorrelationLabel(value: number | null) {
  if (value === null) return "Insufficient data";

  if (value >= 0.7) return "Strong positive";
  if (value >= 0.3) return "Moderate positive";
  if (value > -0.3) return "Weak relationship";
  if (value > -0.7) return "Moderate inverse";

  return "Strong inverse";
}

export default function RelativePerformanceChart({
  gold,
  dxy,
}: Props) {
  const chartRef = useRef<HTMLDivElement>(null);

  const goldData = normalize(gold);
  const dxyData = normalize(dxy);

  const correlation = calculateCorrelation(gold, dxy);

  useEffect(() => {
    const container = chartRef.current;

    if (!container || !goldData.length || !dxyData.length) return;

    const chart = createChart(container, {
      width: container.clientWidth,
      height: 340,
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
        secondsVisible: false,
      },
      localization: {
        priceFormatter: (price: number) => `${price.toFixed(2)}%`,
      },
    });

    const goldSeries = chart.addSeries(LineSeries, {
      color: "#eab308",
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "Gold",
    });

    const dxySeries = chart.addSeries(LineSeries, {
      color: "#60a5fa",
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "DXY",
    });

    goldSeries.setData(goldData);
    dxySeries.setData(dxyData);

    chart.timeScale().fitContent();

    const observer = new ResizeObserver(() => {
      chart.applyOptions({
        width: container.clientWidth,
      });
    });

    observer.observe(container);

    return () => {
      observer.disconnect();
      chart.remove();
    };
  }, [gold, dxy]);

  if (!goldData.length || !dxyData.length) {
    return (
      <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
        <h2 className="font-semibold text-white">
          Gold vs DXY Relative Performance
        </h2>
        <p className="py-12 text-center text-sm text-slate-400">
          Waiting for both Gold and DXY market data.
        </p>
      </div>
    );
  }

  const goldChange = goldData[goldData.length - 1].value;
  const dxyChange = dxyData[dxyData.length - 1].value;

  return (
    <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
      <div className="mb-5">
        <h2 className="font-semibold text-white">
          Gold vs DXY Relative Performance
        </h2>
        <p className="mt-1 text-xs text-slate-500">
          Percentage change from the first available candle
        </p>
      </div>

      <div className="mb-4 flex flex-wrap gap-6">
        <div>
          <p className="text-xs text-slate-400">Gold (GC=F Futures)</p>
          <p className="mt-1 font-semibold text-yellow-400">
            {goldChange > 0 ? "+" : ""}
            {goldChange.toFixed(2)}%
          </p>
        </div>

        <div>
          <p className="text-xs text-slate-400">US Dollar Index (DXY)</p>
          <p className="mt-1 font-semibold text-blue-400">
            {dxyChange > 0 ? "+" : ""}
            {dxyChange.toFixed(2)}%
          </p>
        </div>
      </div>

      <div ref={chartRef} className="w-full" />

      <div className="mt-4 flex flex-wrap gap-5 text-xs text-slate-400">
        <span className="flex items-center gap-2">
          <span className="h-0.5 w-5 bg-yellow-400" />
          Gold
        </span>
        <span className="flex items-center gap-2">
          <span className="h-0.5 w-5 bg-blue-400" />
          DXY
        </span>
      </div>

      <div className="mt-5 rounded-lg border border-slate-800 bg-[#0B1422] p-4">
        <p className="text-sm font-medium text-white">
          Gold–DXY Correlation
        </p>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-2xl font-bold text-emerald-400">
              {correlation.value === null
                ? "N/A"
                : correlation.value.toFixed(3)}
            </p>

            <p className="mt-1 text-xs text-slate-400">
              {getCorrelationLabel(correlation.value)}
            </p>
          </div>

          <div className="text-right">
            <p className="text-sm text-slate-300">
              {correlation.count} paired returns
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Matching candle timestamps
            </p>
          </div>
        </div>

        <p className="mt-3 text-xs text-slate-500">
          Pearson correlation of percentage returns. Based on
          available matching timestamps; this is descriptive,
          not predictive.
        </p>
      </div>
    </div>
  );
}
