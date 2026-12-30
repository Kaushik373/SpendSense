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
