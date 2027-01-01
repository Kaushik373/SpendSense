/**
 * TypeScript mirrors of the backend's response shapes (backend/app/schemas/*.py).
 * Money is always integer paise, exactly as the API returns it.
 */

export type DbCheck = {
  status: "ok";
  server_time: string; // ISO 8601 timestamp, e.g. "2026-12-28T12:23:05.056839Z"
  postgres_version: string;
  pgvector_enabled: boolean;
};

export type AccountType = "bank" | "card" | "cash" | "wallet";
export type CategoryKind = "expense" | "income" | "transfer";
export type Direction = "out" | "in";
export type PaymentMethod = "upi" | "card" | "cash" | "netbanking" | "other";

export type Account = {
  id: number;
  name: string;
  type: AccountType;
  bank_name: string | null;
  last4: string | null;
  archived: boolean;
};

export type Category = {
  id: number;
  name: string;
  kind: CategoryKind;
  parent_id: number | null;
  is_default: boolean;
};

export type Transaction = {
  id: number;
  account_id: number;
  category_id: number | null;
  date: string; // "2026-12-29"
  amount_paise: number; // negative = money out, positive = money in
  description: string;
  payment_method: PaymentMethod;
  note: string | null;
  source: "manual" | "chat" | "import";
  created_at: string;
  updated_at: string;
};

export type TransactionPage = {
  items: Transaction[];
  total_count: number;
  total_out_paise: number;
  total_in_paise: number;
  page: number;
  page_size: number;
};

/** What a server action returns to a form: an error to show, and the values to refill. */
export type FormState = {
  error?: string;
  field?: string;
  values?: Record<string, string>;
};

export const PAYMENT_METHODS: { value: PaymentMethod; label: string }[] = [
  { value: "upi", label: "UPI" },
  { value: "card", label: "Card" },
  { value: "cash", label: "Cash" },
  { value: "netbanking", label: "Net banking" },
  { value: "other", label: "Other" },
];

export const ACCOUNT_TYPES: { value: AccountType; label: string }[] = [
  { value: "bank", label: "Bank account" },
  { value: "card", label: "Credit card" },
  { value: "cash", label: "Cash" },
  { value: "wallet", label: "Wallet / UPI app" },
];

// ------------------------------------------------------------ statement import (M2)

export type AmountMode = "debit_credit" | "signed" | "amount_and_type";
export type RowStatus = "new" | "duplicate" | "possible_duplicate" | "error";
export type MatchType = "contains" | "exact";

/** Column positions are 0-based indexes into ImportPreview.headers. */
export type ColumnMapping = {
  date: number;
  description: number[];
  amount_mode: AmountMode;
  debit: number | null;
  credit: number | null;
  amount: number | null;
  type_column: number | null;
  negative_is_debit: boolean;
  reference: number | null;
  date_format: string | null;
};

export type PreviewRow = {
  line: number;
  date: string | null;
  amount_paise: number | null;
  description: string;
  category_id: number | null;
  payment_method: PaymentMethod | null;
  status: RowStatus;
  message: string | null;
};

export type ImportPreview = {
  file_type: "csv" | "xlsx" | "xls" | "pdf";
  headers: string[];
  sample_rows: string[][];
  saved_format_name: string | null;
  mapping: ColumnMapping | null;
  mapping_source: "saved" | "given" | "suggested" | "none";
  date_formats: string[];
  rows: PreviewRow[];
  counts: Record<RowStatus, number>;
  date_from: string | null;
  date_to: string | null;
};

export type ImportRecord = {
  id: number;
  account_id: number;
  filename: string;
  file_type: string;
  status: "completed" | "undone";
  rows_in_file: number;
  rows_added: number;
  rows_duplicate: number;
  rows_skipped: number;
  date_from: string | null;
  date_to: string | null;
  created_at: string;
};

export type CategoryRule = {
  id: number;
  pattern: string;
  match_type: MatchType;
  category_id: number;
  source: "seed" | "manual" | "correction";
  is_default: boolean;
};
