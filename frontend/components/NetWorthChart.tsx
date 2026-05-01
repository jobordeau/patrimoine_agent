"use client";

import { useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { NetWorthHistoryPoint } from "@/lib/api";
import { formatCurrency } from "@/lib/utils";
import { cn } from "@/lib/utils";

interface NetWorthChartProps {
  points: NetWorthHistoryPoint[];
}

const RANGES = [
  { label: "1M", days: 30 },
  { label: "3M", days: 90 },
  { label: "6M", days: 180 },
  { label: "1A", days: 365 },
  { label: "TOUT", days: Infinity },
] as const;

export function NetWorthChart({ points }: NetWorthChartProps) {
  const [rangeIdx, setRangeIdx] = useState(3);
  const range = RANGES[rangeIdx];

  const filtered = useMemo(() => {
    if (range.days === Infinity) return points;
    const cutoff = new Date();
    cutoff.setDate(cutoff.getDate() - range.days);
    return points.filter((p) => new Date(p.date) >= cutoff);
  }, [points, range]);

  const data = useMemo(
    () =>
      filtered.map((p) => ({
        date: p.date,
        netWorth: Number(p.net_worth),
      })),
    [filtered]
  );

  return (
    <div className="card p-6">
      <div className="flex items-center justify-between flex-wrap gap-3 mb-6">
        <div>
          <div className="label-eyebrow mb-1">Évolution</div>
          <div className="font-display text-lg italic">Patrimoine dans le temps</div>
        </div>

        <div className="flex gap-1 p-1 bg-bg rounded-md border border-bg-border">
          {RANGES.map((r, i) => (
            <button
              key={r.label}
              onClick={() => setRangeIdx(i)}
              className={cn(
                "px-3 py-1.5 rounded text-xs font-mono uppercase tracking-wider transition-colors",
                i === rangeIdx
                  ? "bg-bg-elevated text-ink"
                  : "text-ink-subtle hover:text-ink"
              )}
            >
              {r.label}
            </button>
          ))}
        </div>
      </div>

      {data.length === 0 ? (
        <div className="h-72 flex items-center justify-center text-ink-subtle text-sm font-mono">
          Pas encore de données sur cette période.
        </div>
      ) : (
        <div className="h-72 -mx-2">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data}>
              <defs>
                <linearGradient id="nwGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#d97706" stopOpacity={0.3} />
                  <stop offset="100%" stopColor="#d97706" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="#2a2620" strokeDasharray="3 6" vertical={false} />
              <XAxis
                dataKey="date"
                tick={{ fill: "#6e665a", fontSize: 11, fontFamily: "Geist Mono" }}
                axisLine={{ stroke: "#2a2620" }}
                tickLine={false}
                tickFormatter={(d) =>
                  new Intl.DateTimeFormat("fr-FR", { month: "short", day: "numeric" }).format(
                    new Date(d)
                  )
                }
                minTickGap={40}
              />
              <YAxis
                tick={{ fill: "#6e665a", fontSize: 11, fontFamily: "Geist Mono" }}
                axisLine={false}
                tickLine={false}
                tickFormatter={(v) => formatCurrency(v, { compact: true, decimals: 0 })}
                width={70}
              />
              <Tooltip
                contentStyle={{
                  background: "#161410",
                  border: "1px solid #2a2620",
                  borderRadius: "6px",
                  fontFamily: "Geist Mono",
                  fontSize: "12px",
                }}
                labelStyle={{ color: "#a39988", marginBottom: "4px" }}
                itemStyle={{ color: "#f4ede0" }}
                labelFormatter={(d) =>
                  new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium" }).format(new Date(d))
                }
                formatter={(v: number) => [formatCurrency(v), "Patrimoine"]}
              />
              <Area
                type="monotone"
                dataKey="netWorth"
                stroke="#d97706"
                strokeWidth={2}
                fill="url(#nwGradient)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
