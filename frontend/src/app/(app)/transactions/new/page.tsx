import { Suspense } from "react";

import { TransactionForm } from "@/components/TransactionForm";
import { listAccounts, listCategories } from "@/lib/api";
import { todayIst } from "@/lib/format";

export default function NewTransactionPage() {
  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-2xl font-semibold tracking-tight">Add transaction</h1>
      <Suspense fallback={<p className="text-sm text-zinc-500">Loading…</p>}>
        <NewTransactionForm />
      </Suspense>
    </div>
  );
}

async function NewTransactionForm() {
  // Both requests run at the same time (Promise.all), not one after the other.
  const [accounts, categories] = await Promise.all([listAccounts(), listCategories()]);
  return <TransactionForm accounts={accounts} categories={categories} today={todayIst()} />;
}
