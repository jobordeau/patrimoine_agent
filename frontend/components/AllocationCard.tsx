"use client";

import type { KindBreakdown } from "@/lib/api";
import { ACCOUNT_KIND_LABELS, formatCurrency } from "@/lib/utils";

interface AllocationProps {
  byKind: KindBreakdown[];
}

// Couleurs par type d'asset, cohérentes avec la palette warm dark.
const KIND_COLORS: Record<string, string> = {
  checking: "#a39988",
  savings: "#7cb342",
  pea: "#d97706",
  pea_pme: "#f59e0b",
  cto: "#fbbf24",
  life_insurance: "#84cc16",
  per: "#65a30d",
  crypto: "#c084fc",
  real_estate: "#06b6d4",
  loan: "#c84a37",
  other: "#6e665a",
};

export function AllocationCard({ byKind }: AllocationProps) {
  // On filtre les passifs pour avoir une répartition d'actifs propre.
  const assets = byKind.filter((k) => k.kind !== "loan" && k.total > 0);
  const totalAssets = assets.reduce((sum, k) => sum + k.total, 0);

  if (assets.length === 0) {
    return (
      <div className="card p-6">
        <div className="label-eyebrow mb-1">Allocation</div>
        <div className="text-ink-subtle text-sm mt-4">
          Ajoute des comptes pour voir ta répartition.
        </div>
      </div>
    );
  }

  return (
    <div className="card p-6">
      <div className="flex items-center justify-between mb-5">
        <div>
          <div className="label-eyebrow mb-1">Allocation</div>
          <div className="font-display text-lg italic">Par type d'actif</div>
        </div>
      </div>

      {/* Barre stacked horizontale, plus moderne qu'un camembert */}
      <div className="h-3 w-full flex rounded-full overflow-hidden mb-6 border border-bg-border">
        {assets.map((k) => (
          <div
            key={k.kind}
            style={{
              width: `${(k.total / totalAssets) * 100}%`,
              background: KIND_COLORS[k.kind] || "#6e665a",
            }}
            className="transition-all hover:opacity-80"
            title={`${ACCOUNT_KIND_LABELS[k.kind]} : ${formatCurrency(k.total)}`}
          />
        ))}
      </div>

      {/* Légende détaillée */}
      <div className="space-y-3">
        {assets
          .sort((a, b) => b.total - a.total)
          .map((k) => {
            const pct = (k.total / totalAssets) * 100;
            return (
              <div key={k.kind} className="flex items-center gap-3">
                <div
                  className="w-2.5 h-2.5 rounded-full shrink-0"
                  style={{ background: KIND_COLORS[k.kind] || "#6e665a" }}
                />
                <div className="flex-1 min-w-0">
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="text-sm truncate">
                      {ACCOUNT_KIND_LABELS[k.kind] || k.kind}
                    </span>
                    <span className="font-mono text-sm tabular-nums shrink-0">
                      {formatCurrency(k.total, { compact: false })}
                    </span>
                  </div>
                  <div className="flex items-baseline justify-between gap-2 mt-0.5">
                    <span className="text-xs text-ink-subtle font-mono">
                      {k.accounts_count} compte{k.accounts_count > 1 ? "s" : ""}
                    </span>
                    <span className="text-xs text-ink-muted font-mono">
                      {pct.toFixed(1)}%
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
      </div>
    </div>
  );
}
