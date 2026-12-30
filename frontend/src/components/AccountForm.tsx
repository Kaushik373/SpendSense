"use client";

import { useActionState } from "react";

import { addAccount } from "@/app/actions/accounts";
import { buttonClass, inputClass, labelClass } from "@/components/ui";
import { ACCOUNT_TYPES, type FormState } from "@/lib/types";

export function AccountForm() {
  const [state, formAction, pending] = useActionState<FormState, FormData>(addAccount, {});
  const v = state.values ?? {};

  return (
    <form
      action={formAction}
      className="grid grid-cols-2 items-end gap-3 rounded-xl border border-zinc-500/20 p-4 md:grid-cols-5"
    >
      <div className="col-span-2">
        <label htmlFor="name" className={labelClass}>
          Name
        </label>
        <input
          id="name"
          name="name"
          placeholder="e.g. HDFC Savings"
          required
          maxLength={100}
          defaultValue={v.name}
          className={inputClass}
        />
      </div>
      <div>
        <label htmlFor="type" className={labelClass}>
          Type
        </label>
        <select id="type" name="type" defaultValue={v.type ?? "bank"} className={inputClass}>
          {ACCOUNT_TYPES.map((t) => (
            <option key={t.value} value={t.value}>
              {t.label}
            </option>
          ))}
        </select>
      </div>
      <div>
        <label htmlFor="bank_name" className={labelClass}>
          Bank (optional)
        </label>
        <input
          id="bank_name"
          name="bank_name"
          maxLength={100}
          defaultValue={v.bank_name}
          className={inputClass}
        />
      </div>
      <div>
        <label htmlFor="last4" className={labelClass}>
          Last 4 digits (optional)
        </label>
        <input
          id="last4"
          name="last4"
          inputMode="numeric"
          pattern="[0-9]{4}"
          maxLength={4}
          title="Only the last 4 digits, never the full number"
          defaultValue={v.last4}
          className={inputClass}
        />
      </div>
      <div className="col-span-2 flex items-center gap-4 md:col-span-5">
        <button type="submit" disabled={pending} className={buttonClass}>
          {pending ? "Adding…" : "Add account"}
        </button>
        {state.error && (
          <p role="alert" className="text-sm text-red-600 dark:text-red-400">
            {state.error}
          </p>
        )}
      </div>
    </form>
  );
}
