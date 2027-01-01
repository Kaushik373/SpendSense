import Link from "next/link";
import { Suspense } from "react";

import { ImportWizard } from "@/components/ImportWizard";
import { listAccounts, listCategories } from "@/lib/api";

export default function ImportPage() {
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Import a statement</h1>
          <p className="text-sm text-zinc-500">
            Read in your computer&apos;s memory on our server and never stored. Account numbers are
            masked to the last 4 digits; rows already imported are skipped.
          </p>
        </div>
        <Link href="/import/history" className="text-sm text-zinc-500 hover:underline">
          Import history →
        </Link>
      </div>
      <Suspense fallback={<p className="text-sm text-zinc-500">Loading…</p>}>
        <Wizard />
      </Suspense>
    </div>
  );
}

async function Wizard() {
  const [accounts, categories] = await Promise.all([listAccounts(), listCategories()]);
  return <ImportWizard accounts={accounts} categories={categories} />;
}
