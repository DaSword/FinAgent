import { useEffect, useRef } from "react";
import {
  CandlestickSeries,
  LineSeries,
  createChart,
  type IChartApi,
  type Time,
} from "lightweight-charts";
import type { MarketData, PricePoint } from "../../lib/types";

interface Props {
  data: MarketData;
}

export function Chart({ data }: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const ink = getComputedStyle(document.documentElement).getPropertyValue("--ink").trim();
    const inkMute = getComputedStyle(document.documentElement).getPropertyValue("--ink-mute").trim();
    const hairline = getComputedStyle(document.documentElement).getPropertyValue("--hairline").trim();
    const green = getComputedStyle(document.documentElement).getPropertyValue("--green").trim();
    const red = getComputedStyle(document.documentElement).getPropertyValue("--red").trim();
    const gold = getComputedStyle(document.documentElement).getPropertyValue("--gold").trim();
    const goldSoft = getComputedStyle(document.documentElement).getPropertyValue("--gold-soft").trim();

    const chart = createChart(el, {
      width: el.clientWidth,
      height: 300,
      layout: {
        background: { color: "transparent" },
        textColor: inkMute,
        fontFamily: '"JetBrains Mono Variable", monospace',
        fontSize: 10,
      },
      grid: {
        vertLines: { color: hairline, style: 0 },
        horzLines: { color: hairline, style: 0 },
      },
      rightPriceScale: {
        borderColor: hairline,
      },
      timeScale: {
        borderColor: hairline,
        timeVisible: false,
      },
      crosshair: {
        vertLine: { color: ink, width: 1, style: 3 },
        horzLine: { color: ink, width: 1, style: 3 },
      },
    });
    chartRef.current = chart;

    const candles = chart.addSeries(CandlestickSeries, {
      upColor: green,
      downColor: red,
      borderUpColor: green,
      borderDownColor: red,
      wickUpColor: green,
      wickDownColor: red,
    });
    candles.setData(
      data.history.map((p: PricePoint) => ({
        time: p.time as Time,
        open: p.open,
        high: p.high,
        low: p.low,
        close: p.close,
      })),
    );

    if (data.ma20) {
      const ma20 = chart.addSeries(LineSeries, {
        color: gold,
        lineWidth: 1,
        priceLineVisible: false,
        lastValueVisible: false,
        crosshairMarkerVisible: false,
      });
      ma20.setData(
        data.history
          .map((p, i) => ({ time: p.time as Time, value: data.ma20![i] }))
          .filter((d) => !Number.isNaN(d.value)),
      );
    }
    if (data.ma50) {
      const ma50 = chart.addSeries(LineSeries, {
        color: goldSoft,
        lineWidth: 1,
        priceLineVisible: false,
        lastValueVisible: false,
        crosshairMarkerVisible: false,
      });
      ma50.setData(
        data.history
          .map((p, i) => ({ time: p.time as Time, value: data.ma50![i] }))
          .filter((d) => !Number.isNaN(d.value)),
      );
    }

    chart.timeScale().fitContent();

    const ro = new ResizeObserver(() => {
      if (el) chart.applyOptions({ width: el.clientWidth });
    });
    ro.observe(el);

    return () => {
      ro.disconnect();
      chart.remove();
      chartRef.current = null;
    };
  }, [data]);

  return (
    <section className="mb-12">
      <div className="flex items-baseline justify-between mb-4">
        <p className="label">Price · 1 year, weekly</p>
        <div className="flex gap-6 text-xs">
          <Legend swatch="var(--green)" label="Up week" />
          <Legend swatch="var(--red)" label="Down week" />
          <Legend swatch="var(--gold)" label="MA20" />
          <Legend swatch="var(--gold-soft)" label="MA50" />
        </div>
      </div>
      <div ref={containerRef} className="w-full" />
      {data.technicals && data.technicals.length > 0 && (
        <div className="mt-6 grid grid-cols-4 gap-x-6 gap-y-3">
          {data.technicals.map((t) => (
            <div key={t.label}>
              <p className="label mb-1">{t.label}</p>
              <p className="num text-base">{t.value}</p>
              {t.interpretation && (
                <p className="body text-xs text-ink-mute mt-0.5 leading-snug">{t.interpretation}</p>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

function Legend({ swatch, label }: { swatch: string; label: string }) {
  return (
    <span className="flex items-center gap-1.5">
      <span className="inline-block w-3 h-[2px]" style={{ backgroundColor: swatch }} />
      <span className="label !text-[0.65rem]">{label}</span>
    </span>
  );
}
