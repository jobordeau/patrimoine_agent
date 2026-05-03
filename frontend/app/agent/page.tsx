"use client";

import { useEffect, useRef, useState } from "react";
import useSWR from "swr";
import {
  Send,
  Sparkles,
  Loader2,
  Check,
  X,
  AlertCircle,
  RefreshCw,
} from "lucide-react";
import { api, type ChatMessage, type PendingAction } from "@/lib/api";
import { cn } from "@/lib/utils";

// Suggestions de questions affichées tant qu'aucun message n'a été envoyé.
const SUGGESTIONS = [
  "C'est quoi mon patrimoine net ?",
  "Quelles sont mes plus grosses dépenses ce mois-ci ?",
  "Combien j'ai dépensé en restaurants depuis 3 mois ?",
  "Liste mes abonnements récurrents.",
  "Quelle est l'évolution de mon patrimoine sur 6 mois ?",
];

export default function AgentPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null);
  const [error, setError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  // Statut du LLM (Ollama dispo ? OpenRouter configuré ?)
  const { data: llmStatus, mutate: refreshStatus } = useSWR(
    "agent-status",
    () => api.agentStatus(),
    { refreshInterval: 30_000 }
  );

  // Auto-scroll vers le bas à chaque nouveau message
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, pendingAction, loading]);

  const handleSend = async (text?: string) => {
    const content = (text ?? input).trim();
    if (!content || loading) return;

    setError(null);
    setInput("");
    const newUserMsg: ChatMessage = { role: "user", content };
    const updated = [...messages, newUserMsg];
    setMessages(updated);
    setLoading(true);

    try {
      const response = await api.agentChat(updated);
      setMessages([...updated, ...response.new_messages]);
      if (response.pending_action) {
        setPendingAction(response.pending_action);
      }
    } catch (e: any) {
        const detail = e?.details?.detail;
        const msg = typeof detail === "string"
            ? detail
            : detail
                ? JSON.stringify(detail)
                : (e?.message || "Erreur inconnue");
        setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleConfirm = async () => {
    if (!pendingAction) return;
    setLoading(true);
    try {
      const result = await api.confirmAction(pendingAction.action_id);
      // Ajoute un message système-like dans la conversation pour montrer le résultat.
      const summary =
        result.status === "confirmed"
          ? `✓ Action exécutée : ${pendingAction.description}.`
          : `❌ Action échouée : ${JSON.stringify(result.result)}`;
      setMessages((m) => [
        ...m,
        { role: "tool", tool_call_id: pendingAction.action_id, content: summary },
        { role: "assistant", content: summary },
      ]);
      setPendingAction(null);
    } catch (e: any) {
      setError(e?.details?.detail || e?.message);
    } finally {
      setLoading(false);
    }
  };

  const handleReject = async () => {
    if (!pendingAction) return;
    try {
      await api.rejectAction(pendingAction.action_id);
      setMessages((m) => [
        ...m,
        { role: "assistant", content: "_Action annulée._" },
      ]);
      setPendingAction(null);
    } catch (e: any) {
      setError(e?.details?.detail || e?.message);
    }
  };

  const resetConversation = () => {
    setMessages([]);
    setPendingAction(null);
    setError(null);
  };

  // Filtre pour n'afficher que les messages "humains" (user + assistant final),
  // pas les tool_calls intermédiaires.
  const visibleMessages = messages.filter(
    (m) =>
      (m.role === "user" || m.role === "assistant") &&
      m.content &&
      m.content.trim() !== ""
  );

  return (
    <div className="flex flex-col h-[calc(100vh-6rem)]">
      {/* Header */}
      <header className="flex items-baseline justify-between flex-wrap gap-2 mb-6 shrink-0">
        <div>
          <div className="label-eyebrow mb-1">Discussion</div>
          <h1 className="font-display text-3xl lg:text-4xl italic tracking-tight">
            Agent IA
          </h1>
        </div>
        <div className="flex items-center gap-3">
          <LLMStatusBadge status={llmStatus} onRefresh={refreshStatus} />
          {messages.length > 0 && (
            <button
              onClick={resetConversation}
              className="text-xs font-mono uppercase tracking-wider2 text-ink-muted hover:text-ink transition-colors"
            >
              Nouvelle conversation
            </button>
          )}
        </div>
      </header>

      {/* Zone de chat */}
      <div
        ref={scrollRef}
        className="flex-1 overflow-y-auto card p-6 space-y-5 mb-4 min-h-0"
      >
        {visibleMessages.length === 0 && !loading ? (
          <EmptyChat onSelect={handleSend} disabled={loading || !llmStatus?.available} />
        ) : (
          <>
            {visibleMessages.map((msg, i) => (
              <MessageBubble key={i} message={msg} />
            ))}
            {loading && (
              <div className="flex items-center gap-2 text-ink-subtle text-sm font-mono">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                <span>L'agent réfléchit…</span>
              </div>
            )}
          </>
        )}

        {/* Action en attente de confirmation */}
        {pendingAction && (
          <PendingActionCard
            action={pendingAction}
            onConfirm={handleConfirm}
            onReject={handleReject}
            disabled={loading}
          />
        )}

        {error && (
          <div className="flex items-start gap-2 p-3 rounded-md bg-negative/10 border border-negative/30">
            <AlertCircle className="w-4 h-4 text-negative shrink-0 mt-0.5" />
            <div className="text-xs text-negative font-mono">{error}</div>
          </div>
        )}
      </div>

      {/* Input */}
      <div className="shrink-0">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="card p-2 flex items-center gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={
              llmStatus?.available
                ? "Pose une question sur ton patrimoine…"
                : "LLM indisponible — vérifie Ollama ou ta clé OpenRouter"
            }
            disabled={loading || !llmStatus?.available}
            className="flex-1 px-3 py-2.5 bg-transparent text-sm placeholder:text-ink-subtle focus:outline-none disabled:opacity-50"
          />
          <button
            type="submit"
            disabled={!input.trim() || loading || !llmStatus?.available}
            className="p-2.5 bg-accent hover:bg-accent-hover text-bg rounded-md disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          >
            {loading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Send className="w-4 h-4" strokeWidth={2} />
            )}
          </button>
        </form>
        <div className="text-xs text-ink-subtle font-mono mt-2 px-2">
          {llmStatus?.model_name || llmStatus?.model || "—"} ·{" "}
          {llmStatus?.mode === "local" ? "100% local" : "cloud (anonymisation à venir)"}
        </div>
      </div>
    </div>
  );
}

function LLMStatusBadge({
  status,
  onRefresh,
}: {
  status: { available: boolean; mode: string; error?: string } | undefined;
  onRefresh: () => void;
}) {
  if (!status) {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs font-mono text-ink-subtle">
        <Loader2 className="w-3 h-3 animate-spin" /> vérification…
      </span>
    );
  }
  return (
    <button
      onClick={onRefresh}
      className={cn(
        "inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-mono uppercase tracking-wider2 transition-colors",
        status.available
          ? "bg-positive/10 text-positive hover:bg-positive/20"
          : "bg-negative/10 text-negative hover:bg-negative/20"
      )}
      title={status.error}
    >
      <span
        className={cn(
          "w-1.5 h-1.5 rounded-full",
          status.available ? "bg-positive" : "bg-negative"
        )}
      />
      {status.available ? `${status.mode} OK` : "indisponible"}
      <RefreshCw className="w-3 h-3 opacity-50" />
    </button>
  );
}

function EmptyChat({
  onSelect,
  disabled,
}: {
  onSelect: (text: string) => void;
  disabled: boolean;
}) {
  return (
    <div className="text-center py-8 lg:py-12">
      <div className="inline-flex items-center justify-center w-12 h-12 rounded-full bg-accent/10 border border-accent/20 mb-4">
        <Sparkles className="w-5 h-5 text-accent" strokeWidth={1.5} />
      </div>
      <h2 className="font-display text-2xl italic mb-2">
        Discute avec ton patrimoine
      </h2>
      <p className="text-ink-muted text-sm max-w-md mx-auto mb-8 leading-relaxed">
        L'agent a accès en lecture à tes comptes, transactions et catégories.
        Toute action de modification te sera demandée explicitement.
      </p>
      <div className="flex flex-wrap gap-2 justify-center max-w-2xl mx-auto">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            disabled={disabled}
            onClick={() => onSelect(s)}
            className="px-3 py-2 bg-bg-elevated hover:bg-bg-border text-xs rounded-full transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
          >
            {s}
          </button>
        ))}
      </div>
    </div>
  );
}

function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";
  return (
    <div className={cn("flex gap-3", isUser && "flex-row-reverse")}>
      <div
        className={cn(
          "shrink-0 w-7 h-7 rounded-full flex items-center justify-center text-xs font-mono",
          isUser ? "bg-bg-elevated text-ink" : "bg-accent/15 text-accent"
        )}
      >
        {isUser ? "T" : <Sparkles className="w-3.5 h-3.5" strokeWidth={1.5} />}
      </div>
      <div
        className={cn(
          "max-w-[85%] px-4 py-2.5 rounded-lg text-sm leading-relaxed",
          isUser ? "bg-accent/10 text-ink" : "bg-bg-elevated text-ink"
        )}
      >
        <FormattedContent content={message.content} />
      </div>
    </div>
  );
}

/** Rendu markdown très léger (gras, italique, listes, retours ligne, code inline). */
function FormattedContent({ content }: { content: string }) {
  // Échappe d'abord, puis on remplace les tokens markdown.
  const escaped = content
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/\*\*(.+?)\*\*/g, '<strong class="text-accent">$1</strong>')
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/`(.+?)`/g, '<code class="px-1 py-0.5 bg-bg rounded text-xs font-mono">$1</code>')
    .replace(/\n/g, "<br/>");
  return <span dangerouslySetInnerHTML={{ __html: escaped }} />;
}

function PendingActionCard({
  action,
  onConfirm,
  onReject,
  disabled,
}: {
  action: PendingAction;
  onConfirm: () => void;
  onReject: () => void;
  disabled: boolean;
}) {
  return (
    <div className="border border-accent/40 bg-accent/5 rounded-lg p-4 animate-slide-up">
      <div className="flex items-start gap-3 mb-3">
        <Sparkles className="w-4 h-4 text-accent shrink-0 mt-0.5" strokeWidth={1.5} />
        <div className="flex-1">
          <div className="label-eyebrow text-accent mb-1">Action proposée</div>
          <div className="text-sm font-medium">{action.description}</div>
          {Object.keys(action.arguments).length > 0 && (
            <pre className="mt-2 text-xs font-mono text-ink-muted bg-bg p-2 rounded overflow-x-auto">
              {JSON.stringify(action.arguments, null, 2)}
            </pre>
          )}
        </div>
      </div>
      <div className="flex gap-2 justify-end">
        <button
          onClick={onReject}
          disabled={disabled}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-bg-elevated hover:bg-bg-border text-xs rounded-md transition-colors disabled:opacity-30"
        >
          <X className="w-3.5 h-3.5" /> Annuler
        </button>
        <button
          onClick={onConfirm}
          disabled={disabled}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-accent hover:bg-accent-hover text-bg font-medium text-xs rounded-md transition-colors disabled:opacity-30"
        >
          <Check className="w-3.5 h-3.5" /> Confirmer
        </button>
      </div>
    </div>
  );
}
