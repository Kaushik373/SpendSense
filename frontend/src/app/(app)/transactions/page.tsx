import Form from "next/form";
import Link from "next/link";
import { Suspense } from "react";

import { DeleteButton } from "@/components/DeleteButton";
import { buttonClass, inputClass, labelClass, secondaryButtonClass } from "@/components/ui";
import { listAccounts, listCategories, listTransactions, type TransactionFilters } from "@/lib/api";
import { formatDate, formatInr } from "@/lib/format";
import { PAYMENT_METHODS, type Account, type Category } from "@/lib/types";

type SearchParams = PageProps<"/transactions">["searchParams"];

const FILTER_KEYS = ["date_from", "date_to", "account_id", "category_id", "q", "page"] as const;

export default function TransactionsPage({ searchParams }: PageProps<"/transactions">) {
  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold tracking-tight">Transactions</h1>
        <Link href="/transactions/new" className={buttonClass}>
          + Add
        </Link>
      </div>
      <Suspense fallback={<p className="text-sm text-zinc-500">Loading transactions…</p>}>
        <TransactionsView searchParams={searchParams} />
      </Suspense>
    </div>
  );
}

async function TransactionsView({ searchParams }: { searchParams: SearchParams }) {
  const raw = await searchParams;
  // The filters live in the URL (?category_id=3&q=swiggy), so a filtered view can be
  // bookmarked or shared, and the Back button works.
  const filters: TransactionFilters = {};
  for (const key of FILTER_KEYS) {
    const value = raw[key];
    if (typeof value === "string" && value) filters[key] = value;
  }

  const [page, accounts, categories] = await Promise.all([
    listTransactions(filters),
    listAccounts(true),
    listCategories(),
  ]);
  const accountName = new Map(accounts.map((a) => [a.id, a.name]));
  const categoryName = new Map(categories.map((c) => [c.id, c.name]));
  const methodLabel = new Map(PAYMENT_METHODS.map((m) => [m.value, m.label]));
  const lastPage = Math.max(1, Math.ceil(page.total_count / page.page_size));

  return (
    <>
      <FilterBar filters={filters} accounts={accounts} categories={categories} />

      {/* Totals come from the backend and cover ALL matching rows, not only this page. */}
      <p className="text-sm text-zinc-500">
        {page.total_count} transaction{page.total_count === 1 ? "" : "s"} · Spent{" "}
        <span className="font-medium text-red-600 dark:text-red-400">
          {formatInr(page.total_out_paise)}
        </span>{" "}
        · Received{" "}
        <span className="font-medium text-emerald-600 dark:text-emerald-400">
          {formatInr(page.total_in_paise)}
        </span>
      </p>

      {page.items.length === 0 ? (
        <p className="rounded-xl border border-dashed border-zinc-500/30 p-8 text-center text-sm text-zinc-500">
          No transactions here yet.{" "}
          <Link href="/transactions/new" className="text-emerald-600 underline">
            Add one
          </Link>
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-zinc-500">
              <tr className="border-b border-zinc-500/20">
                <th className="py-2 pr-4 font-medium">Date</th>
                <th className="py-2 pr-4 font-medium">Description</th>
                <th className="py-2 pr-4 font-medium">Category</th>
                <th className="py-2 pr-4 font-medium">Account</th>
                <th className="py-2 pr-4 font-medium">Via</th>
                <th className="py-2 pr-4 text-right font-medium">Amount</th>
                <th className="py-2" />
              </tr>
            </thead>
            <tbody>
              {page.items.map((t) => (
                <tr key={t.id} className="border-b border-zinc-500/10 align-top">
                  <td className="whitespace-nowrap py-2 pr-4">{formatDate(t.date)}</td>
                  <td className="py-2 pr-4">
                    {t.description}
                    {t.note && <p className="text-xs text-zinc-500">{t.note}</p>}
                  </td>
                  <td className="py-2 pr-4">
                    {t.category_id ? (
                      categoryName.get(t.category_id)
                    ) : (
                      <span className="text-zinc-500">Uncategorised</span>
                    )}
                  </td>
                  <td className="py-2 pr-4">{accountName.get(t.account_id)}</td>
                  <td className="py-2 pr-4">{methodLabel.get(t.payment_method)}</td>
                  <td
                    className={`whitespace-nowrap py-2 pr-4 text-right font-medium tabular-nums ${
                      t.amount_paise < 0
                        ? "text-red-600 dark:text-red-400"
                        : "text-emerald-600 dark:text-emerald-400"
                    }`}
                  >
                    {formatInr(t.amount_paise)}
                  </td>
                  <td className="py-2">
                    <div className="flex gap-3">
                      <Link
                        href={`/transactions/${t.id}/edit`}
                        className="text-xs text-zinc-500 hover:underline"
                      >
                        Edit
                      </Link>
                      <DeleteButton id={t.id} label={t.description} />
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {lastPage > 1 && (
        <nav className="flex items-center gap-4 text-sm">
          {page.page > 1 && (
            <Link href={pageHref(filters, page.page - 1)} className={secondaryButtonClass}>
              ← Newer
            </Link>
          )}
          <span className="text-zinc-500">
            Page {page.page} of {lastPage}
          </span>
          {page.page < lastPage && (
            <Link href={pageHref(filters, page.page + 1)} className={secondaryButtonClass}>
              Older →
            </Link>
          )}
        </nav>
      )}
    </>
  );
}

function pageHref(filters: TransactionFilters, page: number): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value && key !== "page") params.set(key, value);
  }
  params.set("page", String(page));
  return `/transactions?${params}`;
}

/**
 * A plain GET form: submitting puts the fields into the URL (?q=...&category_id=...).
 * <Form> from next/form does that as a fast client-side navigation instead of a full reload.
 */
function FilterBar({
  filters,
  accounts,
  categories,
}: {
  filters: TransactionFilters;
  accounts: Account[];
  categories: Category[];
}) {
  const parents = categories.filter((c) => c.parent_id === null);
  return (
    <Form
      action="/transactions"
      className="grid grid-cols-2 items-end gap-3 rounded-xl border border-zinc-500/20 p-4 md:grid-cols-6"
    >
      <div className="col-span-2">
        <label htmlFor="q" className={labelClass}>
          Search
        </label>
        <input
          id="q"
          name="q"
          placeholder="Description or note"
          defaultValue={filters.q}
          className={inputClass}
        />
      </div>
      <div>
        <label htmlFor="date_from" className={labelClass}>
          From
        </label>
        <input
          id="date_from"
          name="date_from"
          type="date"
          defaultValue={filters.date_from}
          className={inputClass}
        />
      </div>
      <div>
        <label htmlFor="date_to" className={labelClass}>
          To
        </label>
        <input
          id="date_to"
          name="date_to"
          type="date"
          defaultValue={filters.date_to}
          className={inputClass}
        />
      </div>
      <div>
        <label htmlFor="category_id" className={labelClass}>
          Category
        </label>
        <select
          id="category_id"
          name="category_id"
          defaultValue={filters.category_id ?? ""}
          className={inputClass}
        >
          <option value="">All</option>
          {parents.map((parent) => (
            <optgroup key={parent.id} label={parent.name}>
              <option value={parent.id}>All {parent.name}</option>
              {categories
                .filter((c) => c.parent_id === parent.id)
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
            </optgroup>
          ))}
        </select>
      </div>
      <div>
        <label htmlFor="account_id" className={labelClass}>
          Account
        </label>
        <select
          id="account_id"
          name="account_id"
          defaultValue={filters.account_id ?? ""}
          className={inputClass}
        >
          <option value="">All</option>
          {accounts.map((a) => (
            <option key={a.id} value={a.id}>
              {a.name}
            </option>
          ))}
        </select>
      </div>
      <div className="col-span-2 flex gap-3 md:col-span-6">
        <button type="submit" className={buttonClass}>
          Apply filters
        </button>
        <Link href="/transactions" className={secondaryButtonClass}>
          Clear
        </Link>
      </div>
    </Form>
  );
}
