"use client";

import { TrendingUp, TrendingDown } from "lucide-react";
import type { NetWorthSnapshot } from "@/lib/api";
import { formatCurrency } from "@/lib/utils";
import { cn } from "@/lib/utils";

interface NetWorthHeroProps {
  snapshot: NetWorthSnapshot;
  variation?: { value: number; pct: number; period: string } | null;
}

export function NetWorthHero({ snapshot, variation }: NetWorthHeroProps) {
  const isPositive = snapshot.net_worth >= 0;
  const variationPositive = variation ? variation.value >= 0 : null;

  return (
    <div className="relative overflow-hidden card p-8 lg:p-10">
      {/* Décoration : grand chiffre fantôme en arrière-plan */}
      <div
        aria-hidden
        className="absolute -right-8 -top-12 text-[14rem] font-display italic text-bg-elevated/40 select-none pointer-events-none leading-none"
      >
        €
      </div>

      <div className="relative">
        <div className="flex items-baseline justify-between flex-wrap gap-2 mb-4">
          <div className="label-eyebrow">Patrimoine net</div>
          <div className="text-xs font-mono text-ink-subtle">
            au {new Intl.DateTimeFormat("fr-FR", { dateStyle: "long" }).format(new Date(snapshot.as_of))}
          </div>
        </div>

        <div className="flex items-end gap-4 flex-wrap">
          <div
            className={cn(
              "number-display text-display-lg",
              !isPositive && "text-negative"
            )}
          >
            {formatCurrency(snapshot.net_worth, { compact: false, decimals: 2 })}
          </div>

          {variation && (
            <div
              className={cn(
                "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-sm font-mono mb-2",
                variationPositive
                  ? "bg-positive/10 text-positive"
                  : "bg-negative/10 text-negative"
              )}
            >
              {variationPositive ? (
                <TrendingUp className="w-3.5 h-3.5" strokeWidth={2} />
              ) : (
                <TrendingDown className="w-3.5 h-3.5" strokeWidth={2} />
              )}
              <span>
                {variationPositive ? "+" : ""}
                {formatCurrency(variation.value, { compact: true, decimals: 0 })}
              </span>
              <span className="opacity-60">·</span>
              <span>
                {variationPositive ? "+" : ""}
                {variation.pct.toFixed(2)}%
              </span>
              <span className="opacity-60 text-xs">{variation.period}</span>
            </div>
          )}
        </div>

        <div className="mt-8 grid grid-cols-2 gap-px bg-bg-border rounded-md overflow-hidden border border-bg-border">
          <div className="bg-bg-raised p-4">
            <div className="label-eyebrow mb-2">Actifs</div>
            <div className="number-display text-xl text-positive">
              {formatCurrency(snapshot.total_assets, { compact: false })}
            </div>
          </div>
          <div className="bg-bg-raised p-4">
            <div className="label-eyebrow mb-2">Passifs</div>
            <div className="number-display text-xl text-negative">
              {snapshot.total_liabilities > 0 ? "−" : ""}
              {formatCurrency(snapshot.total_liabilities, { compact: false })}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
