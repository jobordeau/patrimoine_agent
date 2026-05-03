"use client";

import { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";
import useSWR from "swr";
import { UploadCloud, FileText, CheckCircle2, AlertCircle } from "lucide-react";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

const SOURCE_LABELS: Record<string, { label: string; hint: string }> = {
  boursobank_csv: {
    label: "BoursoBank — CSV",
    hint: "Espace client → Mes opérations → Exporter (CSV)",
  },
  caisse_epargne_csv: {
    label: "Caisse d'Épargne — CSV",
    hint: "Espace client → Comptes → Télécharger (CSV)",
  },
  revolut_csv: {
    label: "Revolut — CSV",
    hint: "App Revolut → Comptes → ⋮ → Relevé → Excel/CSV",
  },
  ofx: {
    label: "OFX (générique)",
    hint: "Format standard, fonctionne pour BNP, Crédit Agricole, etc.",
  },
};

export default function ImportPage() {
  const [accountId, setAccountId] = useState<string>("");
  const [source, setSource] = useState<string>("boursobank_csv");
  const [file, setFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);
  const [result, setResult] = useState<{
    parsed: number;
    inserted: number;
    skipped: number;
    errors: string[];
  } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const { data: accounts } = useSWR("accounts", () => api.listAccounts());
  const { data: sources } = useSWR("import-sources", () => api.listImportSources());

  const onDrop = useCallback((accepted: File[]) => {
    if (accepted[0]) {
      setFile(accepted[0]);
      setResult(null);
      setError(null);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "text/csv": [".csv"],
      "application/vnd.ms-excel": [".csv"],
      "application/x-ofx": [".ofx", ".qfx"],
      "text/plain": [".csv", ".ofx"],
    },
    maxFiles: 1,
  });

  const handleImport = async () => {
    if (!file || !accountId) return;
    setImporting(true);
    setError(null);
    try {
      const res = await api.importTransactions(accountId, source, file);
      setResult(res);
      setFile(null);
    } catch (err: any) {
      setError(err?.details?.detail || err?.message || "Erreur d'import");
    } finally {
      setImporting(false);
    }
  };

  return (
    <div className="space-y-6">
      <header>
        <div className="label-eyebrow mb-1">Données</div>
        <h1 className="font-display text-3xl lg:text-4xl italic tracking-tight">
          Importer
        </h1>
        <p className="text-ink-muted text-sm mt-3 max-w-2xl">
          Glisse un export CSV ou OFX de ta banque. La dédup garantit que tu peux ré-importer
          le même fichier sans créer de doublons. La catégorisation se fait automatiquement
          après l'import.
        </p>
      </header>

      {/* Étape 1 : compte + source */}
      <div className="card p-6 space-y-5">
        <div>
          <label className="label-eyebrow block mb-2">1. Compte cible</label>
          <select
            value={accountId}
            onChange={(e) => setAccountId(e.target.value)}
            className="w-full px-3 py-2.5 bg-bg border border-bg-border rounded-md text-sm focus:outline-none focus:border-accent"
          >
            <option value="">— Choisir un compte —</option>
            {accounts?.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name} {a.institution ? `(${a.institution})` : ""}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="label-eyebrow block mb-2">2. Format du fichier</label>
          <div className="grid sm:grid-cols-3 gap-3">
            {sources?.sources.map((s) => {
              const info = SOURCE_LABELS[s] ?? { label: s, hint: "" };
              return (
                <button
                  key={s}
                  type="button"
                  onClick={() => setSource(s)}
                  className={cn(
                    "text-left p-3 rounded-md border transition-colors",
                    source === s
                      ? "border-accent bg-accent/10"
                      : "border-bg-border bg-bg hover:bg-bg-elevated"
                  )}
                >
                  <div className="text-sm font-medium mb-1">{info.label}</div>
                  <div className="text-xs text-ink-subtle leading-relaxed">{info.hint}</div>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Étape 3 : upload */}
      <div className="card p-6">
        <label className="label-eyebrow block mb-3">3. Fichier</label>
        <div
          {...getRootProps()}
          className={cn(
            "border-2 border-dashed rounded-lg p-10 text-center transition-all cursor-pointer",
            isDragActive
              ? "border-accent bg-accent/5"
              : "border-bg-border hover:border-ink-subtle hover:bg-bg-elevated/30"
          )}
        >
          <input {...getInputProps()} />
          {file ? (
            <div className="space-y-2">
              <FileText className="w-10 h-10 mx-auto text-accent" strokeWidth={1.2} />
              <div className="font-medium text-sm">{file.name}</div>
              <div className="text-xs text-ink-subtle font-mono">
                {(file.size / 1024).toFixed(1)} ko
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              <UploadCloud
                className={cn(
                  "w-10 h-10 mx-auto transition-colors",
                  isDragActive ? "text-accent" : "text-ink-subtle"
                )}
                strokeWidth={1.2}
              />
              <div className="font-medium text-sm">
                {isDragActive ? "Déposer ici" : "Glisser un fichier ou cliquer"}
              </div>
              <div className="text-xs text-ink-subtle font-mono">
                .csv, .ofx
              </div>
            </div>
          )}
        </div>

        <div className="mt-5 flex justify-end">
          <button
            onClick={handleImport}
            disabled={!file || !accountId || importing}
            className="px-5 py-2.5 bg-accent hover:bg-accent-hover text-bg font-medium text-sm rounded-md disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {importing ? "Import en cours…" : "Importer"}
          </button>
        </div>
      </div>

      {/* Résultat */}
      {result && (
        <div className="card p-6 border-positive/40 animate-slide-up">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="w-5 h-5 text-positive shrink-0 mt-0.5" strokeWidth={1.5} />
            <div className="flex-1">
              <div className="font-display text-lg italic mb-3">Import réussi</div>
              <div className="grid grid-cols-3 gap-px bg-bg-border rounded-md overflow-hidden border border-bg-border">
                <div className="bg-bg p-3 text-center">
                  <div className="number-display text-2xl">{result.inserted}</div>
                  <div className="label-eyebrow mt-1">Insérées</div>
                </div>
                <div className="bg-bg p-3 text-center">
                  <div className="number-display text-2xl text-ink-muted">
                    {result.skipped}
                  </div>
                  <div className="label-eyebrow mt-1">Doublons skip</div>
                </div>
                <div className="bg-bg p-3 text-center">
                  <div className="number-display text-2xl">{result.parsed}</div>
                  <div className="label-eyebrow mt-1">Parsées</div>
                </div>
              </div>
              {result.errors.length > 0 && (
                <div className="mt-4 text-xs text-negative font-mono">
                  {result.errors.length} erreurs (ignorées)
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {error && (
        <div className="card p-5 border-negative/40">
          <div className="flex items-start gap-3">
            <AlertCircle className="w-5 h-5 text-negative shrink-0 mt-0.5" strokeWidth={1.5} />
            <div className="text-sm">
              <div className="font-medium mb-1">Erreur d'import</div>
              <div className="text-ink-muted text-xs font-mono">{error}</div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
