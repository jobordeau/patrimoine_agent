"use client";

import Link from "next/link";
import { ChevronRight } from "lucide-react";
import type { AccountBreakdown } from "@/lib/api";
import { ACCOUNT_KIND_LABELS, formatCurrency } from "@/lib/utils";
import { cn } from "@/lib/utils";

interface AccountsListProps {
  accounts: AccountBreakdown[];
}

export function AccountsList({ accounts }: AccountsListProps) {
  if (accounts.length === 0) {
    return (
      <div className="card p-6">
        <div className="label-eyebrow mb-2">Comptes</div>
        <p className="text-sm text-ink-subtle mt-4">
          Aucun compte. Va sur la page <Link href="/accounts" className="text-accent hover:underline">Comptes</Link> pour en créer un.
        </p>
      </div>
    );
  }

  return (
    <div className="card overflow-hidden">
      <div className="px-6 py-5 flex items-center justify-between border-b border-bg-border">
        <div>
          <div className="label-eyebrow mb-1">Comptes</div>
          <div className="font-display text-lg italic">Détail</div>
        </div>
        <Link
          href="/accounts"
          className="text-xs font-mono uppercase tracking-wider2 text-ink-muted hover:text-accent flex items-center gap-1 transition-colors"
        >
          Tous
          <ChevronRight className="w-3 h-3" />
        </Link>
      </div>

      <div>
        {accounts
          .sort((a, b) => Math.abs(b.balance) - Math.abs(a.balance))
          .map((a) => {
            const isLiability = a.kind === "loan" || a.balance < 0;
            return (
              <div
                key={a.account_id}
                className="px-6 py-4 flex items-center gap-4 border-b border-bg-border last:border-0 hover:bg-bg-elevated/50 transition-colors"
              >
                <div className="flex-1 min-w-0">
                  <div className="font-medium text-sm truncate">{a.account_name}</div>
                  <div className="flex items-center gap-2 text-xs text-ink-subtle font-mono mt-0.5">
                    <span>{ACCOUNT_KIND_LABELS[a.kind] || a.kind}</span>
                    {a.institution && (
                      <>
                        <span className="opacity-40">•</span>
                        <span>{a.institution}</span>
                      </>
                    )}
                  </div>
                </div>
                <div className="text-right">
                  <div
                    className={cn(
                      "font-mono tabular-nums text-sm font-medium",
                      isLiability && "text-negative"
                    )}
                  >
                    {formatCurrency(a.balance, { compact: false })}
                  </div>
                  <div className="text-xs text-ink-subtle font-mono mt-0.5">
                    {a.pct_of_total.toFixed(1)}%
                  </div>
                </div>
              </div>
            );
          })}
      </div>
    </div>
  );
}
