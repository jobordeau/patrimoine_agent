"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LayoutDashboard, Receipt, Wallet, Upload, Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/", label: "Tableau de bord", icon: LayoutDashboard },
  { href: "/accounts", label: "Comptes", icon: Wallet },
  { href: "/transactions", label: "Transactions", icon: Receipt },
  { href: "/import", label: "Importer", icon: Upload },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden lg:flex w-64 shrink-0 border-r border-bg-border bg-bg/60 backdrop-blur-sm flex-col">
      {/* Branding */}
      <div className="px-6 py-7 border-b border-bg-border">
        <div className="flex items-center gap-2.5">
          <div className="w-1.5 h-7 bg-accent rounded-full" />
          <div>
            <div className="font-display text-lg leading-none tracking-tight italic">
              Patrimoine
            </div>
            <div className="label-eyebrow mt-1">v0.1 — local</div>
          </div>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 p-3 space-y-0.5">
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                "group flex items-center gap-3 px-3 py-2.5 rounded-md text-sm transition-all relative",
                active
                  ? "bg-bg-elevated text-ink"
                  : "text-ink-muted hover:bg-bg-raised hover:text-ink"
              )}
            >
              {active && (
                <span className="absolute left-0 top-1/2 -translate-y-1/2 w-0.5 h-5 bg-accent rounded-full" />
              )}
              <Icon className="w-4 h-4 shrink-0" strokeWidth={1.5} />
              <span>{label}</span>
            </Link>
          );
        })}
      </nav>

      {/* Footer / agent IA placeholder */}
      <div className="p-4 border-t border-bg-border">
        <div className="flex items-center gap-2 text-xs text-ink-subtle font-mono uppercase tracking-wider2 mb-2">
          <Sparkles className="w-3.5 h-3.5" strokeWidth={1.5} />
          Agent IA
        </div>
        <div className="text-xs text-ink-muted leading-relaxed">
          Bientôt : chat avec ton patrimoine, swap LLM local/cloud.
        </div>
      </div>
    </aside>
  );
}
