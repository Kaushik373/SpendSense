"use client";

import { deleteTransaction } from "@/app/actions/transactions";

/** Delete with an "are you sure?" first. Client Component because confirm() runs in the browser. */
export function DeleteButton({ id, label }: { id: number; label: string }) {
  return (
    <form
      action={deleteTransaction.bind(null, id)}
      onSubmit={(event) => {
        if (!window.confirm(`Delete "${label}"? This cannot be undone.`)) event.preventDefault();
      }}
    >
      <button type="submit" className="text-xs text-red-600 hover:underline dark:text-red-400">
        Delete
      </button>
    </form>
  );
}
