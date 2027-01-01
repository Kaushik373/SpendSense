import "server-only";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { SESSION_COOKIE } from "@/lib/session";
import type {
  Account,
  Category,
  CategoryRule,
  DbCheck,
  ImportPreview,
  ImportRecord,
  MatchType,
  Transaction,
  TransactionPage,
} from "@/lib/types";

/**
 * The frontend's single door to the FastAPI backend.
 *
 * `server-only`: importing this file from browser code is a build error. Only the Next.js
 * server talks to FastAPI; it forwards the user's session cookie. The browser never sees the
 * backend address or calls it directly.
 */

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

/** Error with the HTTP status and (for 422s) the input field the backend complained about. */
export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number | null,
    public readonly field?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type Options = { method?: string; body?: unknown; auth?: boolean };

async function request<T>(path: string, { method = "GET", body, auth = true }: Options = {}) {
  const headers: Record<string, string> = {};
  // FormData (file uploads) sets its own multipart Content-Type, with the boundary.
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  if (auth) {
    const token = (await cookies()).get(SESSION_COOKIE)?.value;
    if (!token) redirect("/login");
    headers["Cookie"] = `${SESSION_COOKIE}=${token}`;
  }

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
      cache: "no-store",
    });
  } catch {
    // Network failure: backend not running, wrong address, etc.
    throw new ApiError(`Cannot reach the backend at ${API_URL}`, null);
  }

  if (response.status === 401 && auth) redirect("/login"); // expired or invalid session
  if (!response.ok) throw await toApiError(response);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

async function toApiError(response: Response): Promise<ApiError> {
  try {
    const data = await response.json();
    // Our domain errors: {"detail": "...", "field": "..."}.
    if (typeof data.detail === "string") {
      return new ApiError(data.detail, response.status, data.field);
    }
    // FastAPI's own validation errors: {"detail": [{"loc": [..., "amount"], "msg": "..."}]}.
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      const first = data.detail[0];
      const field = Array.isArray(first.loc) ? String(first.loc.at(-1)) : undefined;
      return new ApiError(String(first.msg), response.status, field);
    }
  } catch {
    // not JSON: fall through
  }
  return new ApiError(`Backend returned ${response.status}`, response.status);
}

// ------------------------------------------------------------------- system

export function getDbCheck(): Promise<DbCheck> {
  return request<DbCheck>("/api/db-check", { auth: false });
}

// --------------------------------------------------------------------- auth

export function login(email: string, password: string) {
  return request<{ token: string; expires_at: string }>("/api/auth/login", {
    method: "POST",
    body: { email, password },
    auth: false,
  });
}

// ----------------------------------------------------------------- accounts

export function listAccounts(includeArchived = false): Promise<Account[]> {
  return request<Account[]>(`/api/accounts?include_archived=${includeArchived}`);
}

export function createAccount(body: Omit<Account, "id">): Promise<Account> {
  return request<Account>("/api/accounts", { method: "POST", body });
}

export function updateAccount(id: number, body: Omit<Account, "id">): Promise<Account> {
  return request<Account>(`/api/accounts/${id}`, { method: "PUT", body });
}

// --------------------------------------------------------------- categories

export function listCategories(): Promise<Category[]> {
  return request<Category[]>("/api/categories");
}

// ------------------------------------------------------------- transactions

export type TransactionFilters = {
  date_from?: string;
  date_to?: string;
  account_id?: string;
  category_id?: string;
  q?: string;
  page?: string;
};

export function listTransactions(filters: TransactionFilters): Promise<TransactionPage> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value) params.set(key, value);
  }
  return request<TransactionPage>(`/api/transactions?${params}`);
}

export function getTransaction(id: number): Promise<Transaction> {
  return request<Transaction>(`/api/transactions/${id}`);
}

export type TransactionBody = {
  account_id: number;
  category_id: number | null;
  date: string;
  amount: string; // rupees as text, e.g. "250.50"
  direction: "out" | "in";
  description: string;
  payment_method: string;
  note: string | null;
};

export function createTransaction(body: TransactionBody): Promise<Transaction> {
  return request<Transaction>("/api/transactions", { method: "POST", body });
}

export function updateTransaction(id: number, body: TransactionBody): Promise<Transaction> {
  return request<Transaction>(`/api/transactions/${id}`, { method: "PUT", body });
}

export function deleteTransaction(id: number): Promise<void> {
  return request<void>(`/api/transactions/${id}`, { method: "DELETE" });
}

// ------------------------------------------------------------------ imports

/** form: file, account_id, and optionally password, mapping (JSON), format_name. */
export function previewImport(form: FormData): Promise<ImportPreview> {
  return request<ImportPreview>("/api/imports/preview", { method: "POST", body: form });
}

export function importStatement(form: FormData): Promise<ImportRecord> {
  return request<ImportRecord>("/api/imports", { method: "POST", body: form });
}

export function listImports(): Promise<ImportRecord[]> {
  return request<ImportRecord[]>("/api/imports");
}

export function undoImport(id: number): Promise<ImportRecord> {
  return request<ImportRecord>(`/api/imports/${id}/undo`, { method: "POST" });
}

// -------------------------------------------------------------------- rules

export function listRules(): Promise<CategoryRule[]> {
  return request<CategoryRule[]>("/api/rules");
}

export function createRule(body: {
  pattern: string;
  match_type: MatchType;
  category_id: number;
}): Promise<CategoryRule> {
  return request<CategoryRule>("/api/rules", { method: "POST", body });
}

export function deleteRule(id: number): Promise<void> {
  return request<void>(`/api/rules/${id}`, { method: "DELETE" });
}
