"use client";

import { deleteRule } from "@/app/actions/rules";

export function DeleteRuleButton({ id, pattern }: { id: number; pattern: string }) {
  return (
    <form
      action={deleteRule.bind(null, id)}
      onSubmit={(event) => {
        if (!window.confirm(`Delete the rule "${pattern}"?`)) event.preventDefault();
      }}
    >
      <button type="submit" className="text-xs text-red-600 hover:underline dark:text-red-400">
        Delete
      </button>
    </form>
  );
}
