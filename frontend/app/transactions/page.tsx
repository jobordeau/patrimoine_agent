"use client";

import { useState } from "react";
import useSWR from "swr";
import { Search, RefreshCw, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { formatCurrency, formatDate } from "@/lib/utils";
import { cn } from "@/lib/utils";

const PAGE_SIZE = 50;

export default function TransactionsPage() {
  const [search, setSearch] = useState("");
  const [accountId, setAccountId] = useState<string>("");
  const [page, setPage] = useState(0);
  const [recategorizing, setRecategorizing] = useState(false);

  const { data: accounts } = useSWR("accounts", () => api.listAccounts());
  const { data: categories } = useSWR("categories", () => api.listCategories());

  const { data, isLoading, mutate } = useSWR(
    ["transactions", accountId, search, page],
    () =>
      api.listTransactions({
        account_id: accountId || undefined,
        search: search || undefined,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      })
  );

  const categoryById = new Map(categories?.map((c) => [c.id, c]) ?? []);
  const accountById = new Map(accounts?.map((a) => [a.id, a]) ?? []);

  const handleRecategorize = async () => {
    setRecategorizing(true);
    try {
      const result = await api.recategorizeAll(true);
      alert(
        `Catégorisation : ${result.categorized} transactions catégorisées, ` +
          `${result.unmatched} sans match.`
      );
      mutate();
    } finally {
      setRecategorizing(false);
    }
  };

  return (
    <div className="space-y-6">
      <header className="flex items-baseline justify-between flex-wrap gap-2">
        <div>
          <div className="label-eyebrow mb-1">Mouvements</div>
          <h1 className="font-display text-3xl lg:text-4xl italic tracking-tight">
            Transactions
          </h1>
        </div>
        {data && (
          <div className="text-xs font-mono text-ink-subtle">
            {data.total.toLocaleString("fr-FR")} au total
          </div>
        )}
      </header>

      {/* Filtres */}
      <div className="card p-4 flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-ink-subtle" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(0);
            }}
            placeholder="Rechercher dans les libellés…"
            className="w-full pl-10 pr-3 py-2 bg-bg border border-bg-border rounded-md text-sm placeholder:text-ink-subtle focus:outline-none focus:border-accent transition-colors"
          />
        </div>

        <select
          value={accountId}
          onChange={(e) => {
            setAccountId(e.target.value);
            setPage(0);
          }}
          className="px-3 py-2 bg-bg border border-bg-border rounded-md text-sm focus:outline-none focus:border-accent transition-colors"
        >
          <option value="">Tous les comptes</option>
          {accounts?.map((a) => (
            <option key={a.id} value={a.id}>
              {a.name}
            </option>
          ))}
        </select>

        <button
          onClick={handleRecategorize}
          disabled={recategorizing}
          className="inline-flex items-center gap-2 px-3 py-2 bg-bg-elevated hover:bg-bg-border text-sm rounded-md transition-colors disabled:opacity-50"
          title="Re-catégoriser les transactions sans catégorie"
        >
          <Sparkles className={cn("w-4 h-4", recategorizing && "animate-spin")} strokeWidth={1.5} />
          Catégoriser
        </button>
      </div>

      {/* Tableau */}
      <div className="card overflow-hidden">
        {isLoading || !data ? (
          <div className="p-8 text-center text-ink-subtle text-sm font-mono">Chargement…</div>
        ) : data.items.length === 0 ? (
          <div className="p-12 text-center">
            <p className="text-ink-muted text-sm">Aucune transaction.</p>
            <p className="text-ink-subtle text-xs mt-2">
              Importe un CSV pour démarrer.
            </p>
          </div>
        ) : (
          <table className="w-full">
            <thead>
              <tr className="border-b border-bg-border">
                <th className="text-left px-6 py-3 label-eyebrow">Date</th>
                <th className="text-left px-4 py-3 label-eyebrow">Libellé</th>
                <th className="text-left px-4 py-3 label-eyebrow hidden md:table-cell">Compte</th>
                <th className="text-left px-4 py-3 label-eyebrow hidden lg:table-cell">Catégorie</th>
                <th className="text-right px-6 py-3 label-eyebrow">Montant</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((tx) => {
                const cat = tx.category_id ? categoryById.get(tx.category_id) : null;
                const acc = accountById.get(tx.account_id);
                const isExpense = tx.amount < 0;
                return (
                  <tr
                    key={tx.id}
                    className="border-b border-bg-border last:border-0 hover:bg-bg-elevated/30 transition-colors group"
                  >
                    <td className="px-6 py-3 text-xs font-mono text-ink-muted whitespace-nowrap">
                      {formatDate(tx.transaction_date)}
                    </td>
                    <td className="px-4 py-3 text-sm">
                      <div className="truncate max-w-xs lg:max-w-md">{tx.label}</div>
                    </td>
                    <td className="px-4 py-3 text-xs text-ink-subtle font-mono hidden md:table-cell">
                      {acc?.name ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-xs hidden lg:table-cell">
                      {cat ? (
                        <span
                          className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-xs"
                          style={{
                            background: cat.color ? `${cat.color}20` : "#1d1a15",
                            color: cat.color || "#a39988",
                          }}
                        >
                          {cat.icon && <span>{cat.icon}</span>}
                          {cat.name}
                        </span>
                      ) : (
                        <span className="text-ink-subtle italic">non catégorisé</span>
                      )}
                    </td>
                    <td
                      className={cn(
                        "px-6 py-3 text-right font-mono tabular-nums text-sm whitespace-nowrap",
                        isExpense ? "text-ink" : "text-positive"
                      )}
                    >
                      {!isExpense && "+"}
                      {formatCurrency(tx.amount, { compact: false })}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* Pagination */}
      {data && data.total > PAGE_SIZE && (
        <div className="flex items-center justify-between text-sm">
          <div className="text-ink-subtle font-mono text-xs">
            {page * PAGE_SIZE + 1}–{Math.min((page + 1) * PAGE_SIZE, data.total)} sur{" "}
            {data.total.toLocaleString("fr-FR")}
          </div>
          <div className="flex gap-2">
            <button
              onClick={() => setPage(page - 1)}
              disabled={page === 0}
              className="px-3 py-1.5 bg-bg-raised border border-bg-border rounded-md text-xs font-mono uppercase tracking-wider hover:bg-bg-elevated disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
            >
              ← Précédent
            </button>
            <button
              onClick={() => setPage(page + 1)}
              disabled={(page + 1) * PAGE_SIZE >= data.total}
              className="px-3 py-1.5 bg-bg-raised border border-bg-border rounded-md text-xs font-mono uppercase tracking-wider hover:bg-bg-elevated disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
            >
              Suivant →
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
