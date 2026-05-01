"use client";

import { useState } from "react";
import useSWR from "swr";
import { Plus, X } from "lucide-react";
import { api, type AccountKind } from "@/lib/api";
import { ACCOUNT_KIND_LABELS, formatCurrency } from "@/lib/utils";
import { cn } from "@/lib/utils";

const KINDS: AccountKind[] = [
  "checking",
  "savings",
  "pea",
  "pea_pme",
  "cto",
  "life_insurance",
  "per",
  "crypto",
  "real_estate",
  "loan",
  "other",
];

export default function AccountsPage() {
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    name: "",
    kind: "checking" as AccountKind,
    institution: "",
    initial_balance: "0",
  });
  const [submitting, setSubmitting] = useState(false);

  const { data: accounts, mutate } = useSWR("accounts", () => api.listAccounts());

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await api.createAccount({
        name: form.name,
        kind: form.kind,
        institution: form.institution || null,
        currency: "EUR",
        is_active: true,
        include_in_net_worth: true,
        notes: null,
        // @ts-expect-error initial_balance n'est pas dans Account mais accepté à la création
        initial_balance: parseFloat(form.initial_balance) || 0,
      });
      setForm({ name: "", kind: "checking", institution: "", initial_balance: "0" });
      setShowForm(false);
      mutate();
    } catch (err) {
      alert(`Erreur : ${err}`);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <header className="flex items-baseline justify-between flex-wrap gap-2">
        <div>
          <div className="label-eyebrow mb-1">Patrimoine</div>
          <h1 className="font-display text-3xl lg:text-4xl italic tracking-tight">
            Comptes
          </h1>
        </div>
        <button
          onClick={() => setShowForm(!showForm)}
          className={cn(
            "inline-flex items-center gap-2 px-4 py-2 text-sm rounded-md transition-colors",
            showForm
              ? "bg-bg-elevated hover:bg-bg-border text-ink"
              : "bg-accent hover:bg-accent-hover text-bg font-medium"
          )}
        >
          {showForm ? (
            <>
              <X className="w-4 h-4" /> Annuler
            </>
          ) : (
            <>
              <Plus className="w-4 h-4" /> Nouveau compte
            </>
          )}
        </button>
      </header>

      {/* Formulaire de création */}
      {showForm && (
        <form onSubmit={handleSubmit} className="card p-6 space-y-4 animate-slide-up">
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="label-eyebrow block mb-2">Nom</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="ex : BoursoBank Compte Courant"
                className="w-full px-3 py-2 bg-bg border border-bg-border rounded-md text-sm focus:outline-none focus:border-accent"
              />
            </div>
            <div>
              <label className="label-eyebrow block mb-2">Type</label>
              <select
                value={form.kind}
                onChange={(e) => setForm({ ...form, kind: e.target.value as AccountKind })}
                className="w-full px-3 py-2 bg-bg border border-bg-border rounded-md text-sm focus:outline-none focus:border-accent"
              >
                {KINDS.map((k) => (
                  <option key={k} value={k}>
                    {ACCOUNT_KIND_LABELS[k]}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label-eyebrow block mb-2">Établissement</label>
              <input
                value={form.institution}
                onChange={(e) => setForm({ ...form, institution: e.target.value })}
                placeholder="ex : BoursoBank"
                className="w-full px-3 py-2 bg-bg border border-bg-border rounded-md text-sm focus:outline-none focus:border-accent"
              />
            </div>
            <div>
              <label className="label-eyebrow block mb-2">
                Solde initial (€)
              </label>
              <input
                type="number"
                step="0.01"
                value={form.initial_balance}
                onChange={(e) => setForm({ ...form, initial_balance: e.target.value })}
                className="w-full px-3 py-2 bg-bg border border-bg-border rounded-md text-sm font-mono focus:outline-none focus:border-accent"
              />
            </div>
          </div>
          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={submitting || !form.name}
              className="px-4 py-2 bg-accent hover:bg-accent-hover text-bg font-medium text-sm rounded-md disabled:opacity-50 transition-colors"
            >
              {submitting ? "Création…" : "Créer le compte"}
            </button>
          </div>
        </form>
      )}

      {/* Liste */}
      {!accounts ? (
        <div className="card p-8 text-center text-ink-subtle text-sm font-mono">Chargement…</div>
      ) : accounts.length === 0 ? (
        <div className="card p-12 text-center text-ink-muted text-sm">
          Aucun compte. Crée ton premier !
        </div>
      ) : (
        <div className="card overflow-hidden">
          <table className="w-full">
            <thead>
              <tr className="border-b border-bg-border">
                <th className="text-left px-6 py-3 label-eyebrow">Nom</th>
                <th className="text-left px-4 py-3 label-eyebrow">Type</th>
                <th className="text-left px-4 py-3 label-eyebrow hidden md:table-cell">
                  Établissement
                </th>
                <th className="text-right px-6 py-3 label-eyebrow">Solde</th>
              </tr>
            </thead>
            <tbody>
              {accounts.map((a) => (
                <tr
                  key={a.id}
                  className="border-b border-bg-border last:border-0 hover:bg-bg-elevated/30 transition-colors"
                >
                  <td className="px-6 py-4 text-sm font-medium">{a.name}</td>
                  <td className="px-4 py-4 text-xs text-ink-muted font-mono">
                    {ACCOUNT_KIND_LABELS[a.kind]}
                  </td>
                  <td className="px-4 py-4 text-xs text-ink-muted font-mono hidden md:table-cell">
                    {a.institution || "—"}
                  </td>
                  <td
                    className={cn(
                      "px-6 py-4 text-right font-mono tabular-nums text-sm whitespace-nowrap",
                      a.kind === "loan" && "text-negative"
                    )}
                  >
                    {formatCurrency(a.current_balance, { compact: false })}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
