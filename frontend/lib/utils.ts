import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

/**
 * Formate un montant en EUR avec séparateurs de milliers FR.
 * - `compact: true` → 12.5 k€, 1.2 M€ pour les gros chiffres.
 */
export function formatCurrency(
  amount: number,
  options: { currency?: string; compact?: boolean; decimals?: number } = {}
): string {
  const { currency = "EUR", compact = false, decimals = 2 } = options;

  if (compact && Math.abs(amount) >= 1000) {
    const formatter = new Intl.NumberFormat("fr-FR", {
      style: "currency",
      currency,
      notation: "compact",
      compactDisplay: "short",
      maximumFractionDigits: 1,
    });
    return formatter.format(amount);
  }

  return new Intl.NumberFormat("fr-FR", {
    style: "currency",
    currency,
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(amount);
}

export function formatDate(iso: string, format: "short" | "long" = "short"): string {
  const date = new Date(iso);
  if (format === "long") {
    return new Intl.DateTimeFormat("fr-FR", {
      day: "numeric",
      month: "long",
      year: "numeric",
    }).format(date);
  }
  return new Intl.DateTimeFormat("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    year: "2-digit",
  }).format(date);
}

export function formatPercent(value: number, decimals = 1): string {
  return new Intl.NumberFormat("fr-FR", {
    style: "percent",
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value / 100);
}

/** Mapping français des types de compte. */
export const ACCOUNT_KIND_LABELS: Record<string, string> = {
  checking: "Compte courant",
  savings: "Livret",
  pea: "PEA",
  pea_pme: "PEA-PME",
  cto: "CTO",
  life_insurance: "Assurance-vie",
  per: "PER",
  crypto: "Crypto",
  real_estate: "Immobilier",
  loan: "Prêt",
  other: "Autre",
};
