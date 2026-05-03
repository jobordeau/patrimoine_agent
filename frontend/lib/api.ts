/**
 * Client API léger pour le backend FastAPI.
 *
 * En dev, Next.js proxie /api/v1/* vers http://127.0.0.1:8000 grâce à
 * la config rewrites dans next.config.mjs. Donc côté front on appelle
 * juste les chemins relatifs.
 */

const BASE = "/api/v1";

class ApiError extends Error {
  constructor(public status: number, message: string, public details?: unknown) {
    super(message);
  }
}

async function request<T>(
    path: string,
    options: RequestInit = {}
): Promise<T> {
    const res = await fetch(`${BASE}${path}`, {
        headers: {
            "Content-Type": "application/json",
            ...options.headers,
        },
        ...options,
    });

    if (!res.ok) {
        const raw = await res.text();
        let detail: unknown = raw;
        try {
            detail = JSON.parse(raw);
        } catch {
        }
        throw new ApiError(res.status, `API ${res.status}`, detail);
    }

    if (res.status === 204) return undefined as T;
    return res.json();
}

// === Types partagés (miroirs des schémas Pydantic) ===

export type AccountKind =
  | "checking"
  | "savings"
  | "pea"
  | "pea_pme"
  | "cto"
  | "life_insurance"
  | "per"
  | "crypto"
  | "real_estate"
  | "loan"
  | "other";

export interface Account {
  id: string;
  name: string;
  kind: AccountKind;
  institution: string | null;
  currency: string;
  current_balance: number;
  is_active: boolean;
  include_in_net_worth: boolean;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface Category {
  id: string;
  name: string;
  parent_id: string | null;
  icon: string | null;
  color: string | null;
}

export interface Transaction {
  id: string;
  account_id: string;
  transaction_date: string;
  booking_date: string | null;
  amount: number;
  currency: string;
  raw_label: string;
  label: string;
  category_id: string | null;
  notes: string | null;
  transfer_id: string | null;
  external_id: string | null;
  created_at: string;
}

export interface AccountBreakdown {
  account_id: string;
  account_name: string;
  kind: AccountKind;
  institution: string | null;
  balance: number;
  currency: string;
  pct_of_total: number;
}

export interface KindBreakdown {
  kind: AccountKind;
  total: number;
  pct_of_total: number;
  accounts_count: number;
}

export interface NetWorthSnapshot {
  as_of: string;
  total_assets: number;
  total_liabilities: number;
  net_worth: number;
  currency: string;
  by_account: AccountBreakdown[];
  by_kind: KindBreakdown[];
}

export interface NetWorthHistoryPoint {
  date: string;
  net_worth: number;
  total_assets: number;
  total_liabilities: number;
}

export interface NetWorthHistory {
  currency: string;
  points: NetWorthHistoryPoint[];
}

export interface CategoryStat {
  category_id: string | null;
  category_name: string;
  category_icon: string | null;
  category_color: string | null;
  expenses: number;
  income: number;
  count: number;
}

export interface PaginatedTransactions {
  total: number;
  limit: number;
  offset: number;
  items: Transaction[];
}

// === Fonctions API ===

export const api = {
  // Dashboard
  getNetWorth: () => request<NetWorthSnapshot>("/dashboard/net-worth"),
  getNetWorthHistory: (start?: string, end?: string) => {
    const params = new URLSearchParams();
    if (start) params.set("start", start);
    if (end) params.set("end", end);
    const qs = params.toString();
    return request<NetWorthHistory>(
      `/dashboard/net-worth/history${qs ? `?${qs}` : ""}`
    );
  },

  // Accounts
  listAccounts: () => request<Account[]>("/accounts"),
  getAccount: (id: string) => request<Account>(`/accounts/${id}`),
  createAccount: (payload: Partial<Account> & { kind: AccountKind; name: string }) =>
    request<Account>("/accounts", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Categories
  listCategories: () => request<Category[]>("/categories"),

  // Transactions
  listTransactions: (params: {
    account_id?: string;
    category_id?: string;
    start?: string;
    end?: string;
    search?: string;
    limit?: number;
    offset?: number;
  } = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
    });
    return request<PaginatedTransactions>(`/transactions?${qs}`);
  },
  updateTransaction: (id: string, payload: Partial<Transaction>) =>
    request<Transaction>(`/transactions/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteTransaction: (id: string) =>
    request<void>(`/transactions/${id}`, { method: "DELETE" }),
  recategorizeAll: (onlyUncategorized = true) =>
    request<{
      examined: number;
      categorized: number;
      already_categorized: number;
      unmatched: number;
    }>(`/transactions/recategorize?only_uncategorized=${onlyUncategorized}`, {
      method: "POST",
    }),
  statsByCategory: (start?: string, end?: string) => {
    const qs = new URLSearchParams();
    if (start) qs.set("start", start);
    if (end) qs.set("end", end);
    return request<CategoryStat[]>(
      `/transactions/stats/by-category${qs.toString() ? `?${qs}` : ""}`
    );
  },

  // Import
  listImportSources: () => request<{ sources: string[] }>("/import/sources"),
  importTransactions: async (
    accountId: string,
    source: string,
    file: File
  ) => {
    const fd = new FormData();
    fd.append("account_id", accountId);
    fd.append("source", source);
    fd.append("file", file);
    const res = await fetch(`${BASE}/import/transactions`, {
      method: "POST",
      body: fd,
    });
    if (!res.ok) {
      const detail = await res.json().catch(() => res.statusText);
      throw new ApiError(res.status, `Import failed`, detail);
    }
    return res.json() as Promise<{
      parsed: number;
      inserted: number;
      skipped: number;
      errors: string[];
    }>;
  },

  // === Agent IA ===
  agentStatus: () =>
    request<{
      mode: string;
      model: string;
      model_name?: string;
      available: boolean;
      error?: string;
    }>("/agent/status"),
  agentChat: (messages: ChatMessage[]) =>
    request<AgentChatResponse>("/agent/chat", {
      method: "POST",
      body: JSON.stringify({ messages }),
    }),
  confirmAction: (actionId: string) =>
    request<{ status: string; result: any }>(
      `/agent/actions/${actionId}/confirm`,
      { method: "POST" }
    ),
  rejectAction: (actionId: string) =>
    request<{ status: string }>(`/agent/actions/${actionId}/reject`, {
      method: "POST",
    }),
  agentActions: (limit = 50) =>
    request<AgentActionRecord[]>(`/agent/actions?limit=${limit}`),
};

// === Types agent ===

export interface ChatMessage {
  role: "system" | "user" | "assistant" | "tool";
  content: string;
  tool_calls?: Array<{
    id: string;
    type: string;
    function: { name: string; arguments: string };
  }>;
  tool_call_id?: string;
}

export interface PendingAction {
  action_id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  description: string;
}

export interface AgentChatResponse {
  content: string;
  new_messages: ChatMessage[];
  pending_action: PendingAction | null;
  model: string;
  iterations: number;
}

export interface AgentActionRecord {
  id: string;
  tool_name: string;
  arguments: string;
  status: "proposed" | "confirmed" | "rejected" | "failed";
  result: string | null;
  llm_model: string | null;
  created_at: string;
}
