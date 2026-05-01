"use client";

import useSWR from "swr";
import { api } from "@/lib/api";
import { NetWorthHero } from "@/components/NetWorthHero";
import { NetWorthChart } from "@/components/NetWorthChart";
import { AllocationCard } from "@/components/AllocationCard";
import { AccountsList } from "@/components/AccountsList";
import { EmptyState } from "@/components/EmptyState";
import { useMemo } from "react";

export default function DashboardPage() {
  const { data: snapshot, error: snapErr, isLoading: snapLoading } = useSWR(
    "net-worth",
    () => api.getNetWorth(),
    { refreshInterval: 60_000 }
  );
  const { data: history } = useSWR("net-worth-history", () => api.getNetWorthHistory());

  // Calcule la variation 30 jours à partir de l'historique.
  const variation = useMemo(() => {
    if (!history || history.points.length < 2 || !snapshot) return null;
    const cutoff = new Date();
    cutoff.setDate(cutoff.getDate() - 30);
    // On prend le point le plus proche d'il y a 30 jours.
    const before = [...history.points]
      .reverse()
      .find((p) => new Date(p.date) <= cutoff);
    if (!before || Number(before.net_worth) === 0) return null;
    const value = snapshot.net_worth - Number(before.net_worth);
    const pct = (value / Math.abs(Number(before.net_worth))) * 100;
    return { value, pct, period: "30 j" };
  }, [history, snapshot]);

  if (snapErr) {
    return (
      <div className="card p-8 text-center">
        <p className="text-negative font-mono text-sm mb-2">
          Impossible de joindre le backend.
        </p>
        <p className="text-ink-subtle text-xs">
          Lance{" "}
          <code className="text-ink bg-bg-elevated px-1 py-0.5 rounded">
            uvicorn app.main:app --reload
          </code>{" "}
          dans le dossier <code className="text-ink">backend/</code>.
        </p>
      </div>
    );
  }

  if (snapLoading || !snapshot) {
    return (
      <div className="space-y-6">
        <div className="card p-8 animate-pulse">
          <div className="h-4 w-32 bg-bg-elevated rounded mb-4" />
          <div className="h-16 w-72 bg-bg-elevated rounded" />
        </div>
      </div>
    );
  }

  const noData = snapshot.by_account.length === 0;

  return (
    <div className="space-y-6 lg:space-y-8">
      {/* Header */}
      <header className="flex items-baseline justify-between flex-wrap gap-2">
        <div>
          <div className="label-eyebrow mb-1">Tableau de bord</div>
          <h1 className="font-display text-3xl lg:text-4xl italic tracking-tight">
            Vue d'ensemble
          </h1>
        </div>
        <div className="text-xs font-mono text-ink-subtle">
          mis à jour {new Intl.DateTimeFormat("fr-FR", { timeStyle: "short" }).format(new Date())}
        </div>
      </header>

      {noData ? (
        <EmptyState />
      ) : (
        <>
          <NetWorthHero snapshot={snapshot} variation={variation} />
          {history && history.points.length > 0 && <NetWorthChart points={history.points} />}
          <div className="grid lg:grid-cols-2 gap-6">
            <AllocationCard byKind={snapshot.by_kind} />
            <AccountsList accounts={snapshot.by_account} />
          </div>
        </>
      )}
    </div>
  );
}
