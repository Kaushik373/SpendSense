import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";

import { ApiError, getDbCheck } from "@/lib/api";
import { formatIstDateTime } from "@/lib/format";
import type { DbCheck } from "@/lib/types";

/**
 * Home page: quick links, plus the M0 system check proving Next.js -> FastAPI -> Neon works.
 *
 * These are Server Components: they run on the Next.js server, not in the browser, so they
 * can call the backend directly and send finished HTML. The static header is sent immediately;
 * the live database status streams in when ready (that is what <Suspense> does).
 */
export default function HomePage() {
  return (
    <div className="flex max-w-xl flex-col gap-6">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">SpendSense</h1>
        <p className="text-sm text-zinc-500">AI personal finance companion</p>
      </header>

      <div className="flex gap-3">
        <Link
          href="/transactions/new"
          className="rounded-md bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700"
        >
          + Add transaction
        </Link>
        <Link
          href="/transactions"
          className="rounded-md border border-zinc-500/30 px-4 py-2 text-sm hover:bg-zinc-500/10"
        >
          View transactions
        </Link>
        <Link
          href="/import"
          className="rounded-md border border-zinc-500/30 px-4 py-2 text-sm hover:bg-zinc-500/10"
        >
          Import a statement
        </Link>
      </div>

      <Suspense fallback={<LoadingCard />}>
        <DbStatus />
      </Suspense>
    </div>
  );
}

async function DbStatus() {
  // Wait for a real request: this data is live, and the backend is not running
  // while `next build` prerenders pages (e.g. in CI).
  await connection();

  const result = await loadDbCheck();
  return result.ok ? <ConnectedCard data={result.data} /> : <ErrorCard message={result.error} />;
}

/** Fetch the data; turn failures into a value instead of a thrown error. */
async function loadDbCheck(): Promise<{ ok: true; data: DbCheck } | { ok: false; error: string }> {
  try {
    return { ok: true, data: await getDbCheck() };
  } catch (e) {
    return { ok: false, error: e instanceof ApiError ? e.message : "Unexpected error" };
  }
}

function LoadingCard() {
  return (
    <section className="rounded-xl border border-zinc-500/30 p-5 text-sm text-zinc-500">
      Checking database connection…
    </section>
  );
}

function ConnectedCard({ data }: { data: DbCheck }) {
  return (
    <section className="rounded-xl border border-emerald-500/40 bg-emerald-500/5 p-5">
      <p className="mb-4 font-medium text-emerald-600 dark:text-emerald-400">
        ● Connected to Neon via FastAPI
      </p>
      <dl className="grid grid-cols-[max-content_1fr] gap-x-6 gap-y-2 text-sm">
        <dt className="text-zinc-500">Database time (IST)</dt>
        <dd>{formatIstDateTime(data.server_time)}</dd>
        <dt className="text-zinc-500">PostgreSQL</dt>
        <dd>{data.postgres_version}</dd>
        <dt className="text-zinc-500">pgvector</dt>
        <dd>{data.pgvector_enabled ? "enabled" : "not enabled"}</dd>
      </dl>
    </section>
  );
}

function ErrorCard({ message }: { message: string }) {
  return (
    <section className="rounded-xl border border-red-500/40 bg-red-500/5 p-5 text-sm">
      <p className="mb-2 font-medium text-red-600 dark:text-red-400">● Not connected</p>
      <p>{message}</p>
      <p className="mt-2 text-zinc-500">
        Is the backend running? <code>cd backend; uv run uvicorn app.main:app --reload</code>
      </p>
    </section>
  );
}
