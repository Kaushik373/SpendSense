"use client";

import Link from "next/link";
import { useActionState, useState } from "react";

import { saveTransaction } from "@/app/actions/transactions";
import { buttonClass, inputClass, labelClass, secondaryButtonClass } from "@/components/ui";
import { paiseToInput } from "@/lib/format";
import {
  PAYMENT_METHODS,
  type Account,
  type Category,
  type Direction,
  type FormState,
  type Transaction,
} from "@/lib/types";

/** Fields that show their own error message under the input. */
const FIELDS_WITH_MESSAGE = ["amount", "date", "description", "category_id", "account_id", "note"];

type Props = {
  accounts: Account[];
  categories: Category[];
  transaction?: Transaction; // present when editing
  today: string; // "YYYY-MM-DD" in IST, the default date for a new entry
};

/**
 * Add / edit form. A Client Component because the category list reacts to the
 * "Spent / Received" switch as you click it. Saving runs on the server (saveTransaction),
 * and every rule is checked again by the backend; this form only makes mistakes less likely.
 */
export function TransactionForm({ accounts, categories, transaction, today }: Props) {
  const action = saveTransaction.bind(null, transaction?.id ?? null);
  const [state, formAction, pending] = useActionState<FormState, FormData>(action, {});

  // Values to show: what was just submitted (after an error), else the saved transaction.
  const initial: Record<string, string> = state.values ?? {
    direction: transaction && transaction.amount_paise > 0 ? "in" : "out",
    amount: transaction ? paiseToInput(transaction.amount_paise) : "",
    date: transaction?.date ?? today,
    description: transaction?.description ?? "",
    category_id: transaction?.category_id ? String(transaction.category_id) : "",
    account_id: String(transaction?.account_id ?? accounts[0]?.id ?? ""),
    payment_method: transaction?.payment_method ?? "upi",
    note: transaction?.note ?? "",
  };

  const [direction, setDirection] = useState<Direction>(initial.direction === "in" ? "in" : "out");

  // Spending can use expense or transfer categories; money in can use income or transfer.
  const allowedKinds = direction === "out" ? ["expense", "transfer"] : ["income", "transfer"];
  const visible = categories.filter((c) => allowedKinds.includes(c.kind));
  const parentName = new Map(categories.map((c) => [c.id, c.name]));

  const errorFor = (field: string) =>
    state.field === field ? (
      <p className="mt-1 text-xs text-red-600 dark:text-red-400">{state.error}</p>
    ) : null;

  if (accounts.length === 0) {
    return (
      <p className="text-sm">
        First add an account (e.g. your bank or cash) on the{" "}
        <Link href="/accounts" className="text-emerald-600 underline">
          Accounts page
        </Link>
        .
      </p>
    );
  }

  return (
    <form action={formAction} className="grid max-w-xl gap-4">
      <fieldset className="flex gap-2">
        <legend className={labelClass}>Type</legend>
        {(
          [
            ["out", "Spent"],
            ["in", "Received"],
          ] as const
        ).map(([value, label]) => (
          <label
            key={value}
            className={`cursor-pointer rounded-md border px-4 py-2 text-sm ${
              direction === value
                ? value === "out"
                  ? "border-red-500 bg-red-500/10"
                  : "border-emerald-500 bg-emerald-500/10"
                : "border-zinc-500/30"
            }`}
          >
            <input
              type="radio"
              name="direction"
              value={value}
              checked={direction === value}
              onChange={() => setDirection(value)}
              className="sr-only"
            />
            {label}
          </label>
        ))}
      </fieldset>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label htmlFor="amount" className={labelClass}>
            Amount (₹)
          </label>
          <input
            id="amount"
            name="amount"
            inputMode="decimal"
            placeholder="250.00"
            required
            defaultValue={initial.amount}
            className={inputClass}
          />
          {errorFor("amount")}
        </div>
        <div>
          <label htmlFor="date" className={labelClass}>
            Date
          </label>
          <input
            id="date"
            name="date"
            type="date"
            max={today}
            required
            defaultValue={initial.date}
            className={inputClass}
          />
          {errorFor("date")}
        </div>
      </div>

      <div>
        <label htmlFor="description" className={labelClass}>
          Description
        </label>
        <input
          id="description"
          name="description"
          placeholder="e.g. Swiggy, Rent, Salary"
          required
          maxLength={500}
          defaultValue={initial.description}
          className={inputClass}
        />
        {errorFor("description")}
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label htmlFor="category_id" className={labelClass}>
            Category
          </label>
          <select
            id="category_id"
            name="category_id"
            defaultValue={initial.category_id}
            key={direction} // re-create the select when the list of options changes
            className={inputClass}
          >
            <option value="">Uncategorised</option>
            {visible.map((c) => (
              <option key={c.id} value={c.id}>
                {c.parent_id ? `${parentName.get(c.parent_id)} › ${c.name}` : c.name}
              </option>
            ))}
          </select>
          {errorFor("category_id")}
        </div>
        <div>
          <label htmlFor="account_id" className={labelClass}>
            Account
          </label>
          <select
            id="account_id"
            name="account_id"
            defaultValue={initial.account_id}
            className={inputClass}
          >
            {accounts.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
                {a.last4 ? ` ••${a.last4}` : ""}
              </option>
            ))}
          </select>
          {errorFor("account_id")}
        </div>
      </div>

      <div>
        <label htmlFor="payment_method" className={labelClass}>
          Paid via
        </label>
        <select
          id="payment_method"
          name="payment_method"
          defaultValue={initial.payment_method}
          className={inputClass}
        >
          {PAYMENT_METHODS.map((m) => (
            <option key={m.value} value={m.value}>
              {m.label}
            </option>
          ))}
        </select>
      </div>

      <div>
        <label htmlFor="note" className={labelClass}>
          Note (optional)
        </label>
        <textarea
          id="note"
          name="note"
          rows={2}
          maxLength={2000}
          defaultValue={initial.note}
          className={inputClass}
        />
        {errorFor("note")}
      </div>

      {state.error && !FIELDS_WITH_MESSAGE.includes(state.field ?? "") && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          {state.error}
        </p>
      )}

      <div className="flex gap-3">
        <button type="submit" disabled={pending} className={buttonClass}>
          {pending ? "Saving…" : transaction ? "Save changes" : "Add transaction"}
        </button>
        <Link href="/transactions" className={secondaryButtonClass}>
          Cancel
        </Link>
      </div>
    </form>
  );
}
