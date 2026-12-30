import { notFound } from "next/navigation";
import { Suspense } from "react";

import { TransactionForm } from "@/components/TransactionForm";
import { ApiError, getTransaction, listAccounts, listCategories } from "@/lib/api";
import { todayIst } from "@/lib/format";

export default function EditTransactionPage({ params }: PageProps<"/transactions/[id]/edit">) {
  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-2xl font-semibold tracking-tight">Edit transaction</h1>
      <Suspense fallback={<p className="text-sm text-zinc-500">Loading…</p>}>
        <EditForm params={params} />
      </Suspense>
    </div>
  );
}

async function EditForm({ params }: { params: PageProps<"/transactions/[id]/edit">["params"] }) {
  const id = Number((await params).id);
  if (!Number.isInteger(id) || id <= 0) notFound();

  const [transaction, accounts, categories] = await Promise.all([
    getTransaction(id).catch((e: unknown) => {
      if (e instanceof ApiError && e.status === 404) notFound();
      throw e;
    }),
    listAccounts(true), // include archived: the transaction may be on an archived account
    listCategories(),
  ]);

  // Offer active accounts, plus this transaction's own account even if it is archived.
  const usable = accounts.filter((a) => !a.archived || a.id === transaction.account_id);
  return (
    <TransactionForm
      accounts={usable}
      categories={categories}
      transaction={transaction}
      today={todayIst()}
    />
  );
}
