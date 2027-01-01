"use client";

import { undoImport } from "@/app/actions/imports";

/** Undo with an "are you sure?" first (confirm() runs in the browser). */
export function UndoImportButton({ id, added }: { id: number; added: number }) {
  return (
    <form
      action={undoImport.bind(null, id)}
      onSubmit={(event) => {
        const message = `Undo this import? Its ${added} transaction(s) will be deleted, including any edits you made to them.`;
        if (!window.confirm(message)) event.preventDefault();
      }}
    >
      <button type="submit" className="text-xs text-red-600 hover:underline dark:text-red-400">
        Undo
      </button>
    </form>
  );
}
