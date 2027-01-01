import Link from "next/link";
import { Suspense } from "react";

import { UndoImportButton } from "@/components/UndoImportButton";
import { listAccounts, listImports } from "@/lib/api";
import { formatDate, formatIstDateTime } from "@/lib/format";

export default function ImportHistoryPage({ searchParams }: PageProps<"/import/history">) {
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Import history</h1>
          <p className="text-sm text-zinc-500">
            Every upload, with what it added. Undo removes an import&apos;s transactions.
          </p>
        </div>
        <Link href="/import" className="text-sm text-zinc-500 hover:underline">
          ← Import another
        </Link>
      </div>
      <Suspense fallback={<p className="text-sm text-zinc-500">Loading…</p>}>
        <History searchParams={searchParams} />
      </Suspense>
    </div>
  );
}

async function History({
  searchParams,
}: {
  searchParams: PageProps<"/import/history">["searchParams"];
}) {
  const { imported } = await searchParams;
  const [records, accounts] = await Promise.all([listImports(), listAccounts(true)]);
  const accountName = new Map(accounts.map((a) => [a.id, a.name]));
  const justImported = records.find((r) => String(r.id) === imported);

  return (
    <>
      {justImported && (
        <p className="rounded-md bg-emerald-500/10 px-3 py-2 text-sm text-emerald-700 dark:text-emerald-400">
          Imported {justImported.rows_added} new transaction(s)
          {justImported.rows_duplicate
            ? `, skipped ${justImported.rows_duplicate} already imported`
            : ""}
          {justImported.rows_skipped ? `, skipped ${justImported.rows_skipped} other row(s)` : ""}.{" "}
          <Link href="/transactions" className="underline">
            See transactions
          </Link>
        </p>
      )}
      {records.length === 0 ? (
        <p className="text-sm text-zinc-500">No imports yet.</p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-zinc-500/20">
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-zinc-500">
              <tr>
                <th className="px-3 py-2">When</th>
                <th className="px-3 py-2">File</th>
                <th className="px-3 py-2">Account</th>
                <th className="px-3 py-2">Period</th>
                <th className="px-3 py-2 text-right">Added</th>
                <th className="px-3 py-2 text-right">Duplicates</th>
                <th className="px-3 py-2 text-right">Skipped</th>
                <th className="px-3 py-2"></th>
              </tr>
            </thead>
            <tbody>
              {records.map((r) => (
                <tr
                  key={r.id}
                  className={`border-t border-zinc-500/10 ${r.status === "undone" ? "text-zinc-500" : ""}`}
                >
                  <td className="px-3 py-2 whitespace-nowrap">{formatIstDateTime(r.created_at)}</td>
                  <td className="max-w-56 truncate px-3 py-2">{r.filename}</td>
                  <td className="px-3 py-2">{accountName.get(r.account_id) ?? "?"}</td>
                  <td className="px-3 py-2 whitespace-nowrap">
                    {r.date_from && r.date_to
                      ? `${formatDate(r.date_from)} – ${formatDate(r.date_to)}`
                      : "—"}
                  </td>
                  <td className="px-3 py-2 text-right tabular-nums">{r.rows_added}</td>
                  <td className="px-3 py-2 text-right tabular-nums">{r.rows_duplicate}</td>
                  <td className="px-3 py-2 text-right tabular-nums">{r.rows_skipped}</td>
                  <td className="px-3 py-2">
                    {r.status === "undone" ? (
                      <span className="text-xs">Undone</span>
                    ) : r.rows_added > 0 ? (
                      <UndoImportButton id={r.id} added={r.rows_added} />
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
