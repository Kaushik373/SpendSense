import { Suspense } from "react";

import { setArchived } from "@/app/actions/accounts";
import { AccountForm } from "@/components/AccountForm";
import { listAccounts } from "@/lib/api";
import { ACCOUNT_TYPES } from "@/lib/types";

export default function AccountsPage() {
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Accounts</h1>
        <p className="text-sm text-zinc-500">
          Where your money lives. Only the last 4 digits of a number are ever stored.
        </p>
      </div>
      <AccountForm />
      <Suspense fallback={<p className="text-sm text-zinc-500">Loading accounts…</p>}>
        <AccountList />
      </Suspense>
    </div>
  );
}

async function AccountList() {
  const accounts = await listAccounts(true);
  const typeLabel = new Map(ACCOUNT_TYPES.map((t) => [t.value, t.label]));

  if (accounts.length === 0) {
    return <p className="text-sm text-zinc-500">No accounts yet. Add your first one above.</p>;
  }
  return (
    <ul className="divide-y divide-zinc-500/10 rounded-xl border border-zinc-500/20">
      {accounts.map((a) => (
        <li key={a.id} className="flex items-center gap-4 px-4 py-3 text-sm">
          <div className={`flex-1 ${a.archived ? "text-zinc-500" : ""}`}>
            <p className="font-medium">
              {a.name}
              {a.last4 && <span className="text-zinc-500"> ••{a.last4}</span>}
              {a.archived && <span className="ml-2 text-xs">(archived)</span>}
            </p>
            <p className="text-xs text-zinc-500">
              {typeLabel.get(a.type)}
              {a.bank_name ? ` · ${a.bank_name}` : ""}
            </p>
          </div>
          {/* A Server Action bound to this account's id: no client JavaScript needed. */}
          <form action={setArchived.bind(null, a.id, !a.archived)}>
            <button type="submit" className="text-xs text-zinc-500 hover:underline">
              {a.archived ? "Unarchive" : "Archive"}
            </button>
          </form>
        </li>
      ))}
    </ul>
  );
}
