"use client";

import Link from "next/link";
import { ArrowRight, Database } from "lucide-react";

export function EmptyState() {
  return (
    <div className="card p-12 lg:p-16 text-center">
      <div className="inline-flex items-center justify-center w-14 h-14 rounded-full bg-bg-elevated border border-bg-border mb-6">
        <Database className="w-6 h-6 text-ink-muted" strokeWidth={1.5} />
      </div>
      <h2 className="font-display text-2xl italic mb-3">
        Démarre ton suivi
      </h2>
      <p className="text-ink-muted text-sm max-w-md mx-auto mb-8 leading-relaxed">
        Crée ton premier compte (banque, livret, PEA, crypto…) puis importe un CSV
        pour voir ton patrimoine prendre forme.
      </p>
      <div className="flex items-center justify-center gap-3 flex-wrap">
        <Link
          href="/accounts"
          className="inline-flex items-center gap-2 px-4 py-2.5 bg-accent hover:bg-accent-hover text-bg font-medium text-sm rounded-md transition-colors"
        >
          Créer un compte
          <ArrowRight className="w-4 h-4" strokeWidth={2} />
        </Link>
        <Link
          href="/import"
          className="inline-flex items-center gap-2 px-4 py-2.5 bg-bg-elevated hover:bg-bg-border text-ink text-sm rounded-md transition-colors"
        >
          Importer un CSV
        </Link>
      </div>
    </div>
  );
}
