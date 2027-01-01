"use client";

import { useActionState } from "react";

import { addRule } from "@/app/actions/rules";
import { buttonClass, inputClass, labelClass } from "@/components/ui";
import type { FormState } from "@/lib/types";

type Option = { id: number; label: string };

export function RuleForm({ categories }: { categories: Option[] }) {
  const [state, formAction, pending] = useActionState<FormState, FormData>(addRule, {});
  const v = state.values ?? {};

  return (
    <form
      action={formAction}
      className="grid items-end gap-3 rounded-xl border border-zinc-500/20 p-4 md:grid-cols-4"
    >
      <div>
        <label htmlFor="pattern" className={labelClass}>
          When the description contains
        </label>
        <input
          id="pattern"
          name="pattern"
          required
          minLength={2}
          maxLength={100}
          placeholder="e.g. CHAI POINT"
          defaultValue={v.pattern}
          className={inputClass}
        />
      </div>
      <div>
        <label htmlFor="match_type" className={labelClass}>
          Match
        </label>
        <select
          id="match_type"
          name="match_type"
          defaultValue={v.match_type ?? "contains"}
          className={inputClass}
        >
          <option value="contains">Contains these words</option>
          <option value="exact">Is exactly this</option>
        </select>
      </div>
      <div>
        <label htmlFor="category_id" className={labelClass}>
          Put it in
        </label>
        <select
          id="category_id"
          name="category_id"
          required
          defaultValue={v.category_id ?? ""}
          className={inputClass}
        >
          <option value="" disabled>
            Choose a category…
          </option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>
              {c.label}
            </option>
          ))}
        </select>
      </div>
      <button type="submit" disabled={pending} className={buttonClass}>
        {pending ? "Adding…" : "Add rule"}
      </button>
      {state.error && (
        <p role="alert" className="text-sm text-red-600 md:col-span-4 dark:text-red-400">
          {state.error}
        </p>
      )}
    </form>
  );
}
