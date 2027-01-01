"use client";

import { useState, useTransition } from "react";

import { commitImport, previewImport } from "@/app/actions/imports";
import { emptyMapping, MappingEditor } from "@/components/MappingEditor";
import { buttonClass, inputClass, labelClass, secondaryButtonClass } from "@/components/ui";
import { categoryLabels } from "@/lib/categories";
import { formatDate, formatInr } from "@/lib/format";
import type { Account, Category, ColumnMapping, ImportPreview, RowStatus } from "@/lib/types";

type Props = { accounts: Account[]; categories: Category[] };
type Problem = { message: string; field?: string };

const STATUS: Record<RowStatus, { label: string; className: string }> = {
  new: { label: "New", className: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400" },
  duplicate: { label: "Already imported", className: "bg-zinc-500/15 text-zinc-500" },
  possible_duplicate: {
    label: "Maybe typed in already",
    className: "bg-amber-500/15 text-amber-700 dark:text-amber-400",
  },
  error: { label: "Can't read", className: "bg-red-500/15 text-red-700 dark:text-red-400" },
};

/**
 * Upload -> preview -> (confirm columns) -> import.
 *
 * A Client Component: it keeps the chosen File in memory so "update preview" and "import" can
 * send it again without asking you to pick it twice. The server stores nothing between steps.
 * We call the Server Actions ourselves (not via <form action>) because React resets a form
 * after an action, which would clear the chosen file.
 */
export function ImportWizard({ accounts, categories }: Props) {
  const [accountId, setAccountId] = useState(accounts[0] ? String(accounts[0].id) : "");
  const [file, setFile] = useState<File | null>(null);
  const [password, setPassword] = useState("");
  const [needsPassword, setNeedsPassword] = useState(false);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [mapping, setMapping] = useState<ColumnMapping | null>(null);
  const [editing, setEditing] = useState(false);
  const [dirty, setDirty] = useState(false); // mapping changed since the last preview
  const [formatName, setFormatName] = useState("");
  const [includeMaybe, setIncludeMaybe] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [pending, startTransition] = useTransition();
  const labels = categoryLabels(categories);

  function reset() {
    setPreview(null);
    setMapping(null);
    setEditing(false);
    setDirty(false);
    setProblem(null);
  }

  // A layout seen before needs no mapping; a new or edited one sends it (= your confirmation).
  const sendMapping = preview !== null && (preview.mapping_source !== "saved" || editing);

  function buildForm(withMapping: boolean): FormData {
    const form = new FormData();
    if (file) form.append("file", file);
    form.append("account_id", accountId);
    if (password) form.append("password", password);
    if (withMapping && mapping) form.append("mapping", JSON.stringify(mapping));
    if (formatName) form.append("format_name", formatName);
    return form;
  }

  function runPreview(withMapping: boolean) {
    setProblem(null);
    startTransition(async () => {
      const result = await previewImport(buildForm(withMapping));
      if (!result.ok) {
        setProblem({ message: result.error, field: result.field });
        if (result.field === "password") setNeedsPassword(true);
        return;
      }
      const p = result.preview;
      setPreview(p);
      setMapping(p.mapping ?? emptyMapping());
      setEditing(p.mapping_source !== "saved");
      setDirty(false);
    });
  }

  function runImport() {
    setProblem(null);
    const form = buildForm(sendMapping);
    if (includeMaybe) form.append("include_possible_duplicates", "true");
    startTransition(async () => {
      const result = await commitImport(form); // redirects on success
      if (result && !result.ok) setProblem({ message: result.error, field: result.field });
    });
  }

  if (accounts.length === 0) {
    return (
      <p className="text-sm text-zinc-500">
        Add an account first (Accounts page), then import its statement.
      </p>
    );
  }

  const toImport = preview
    ? preview.counts.new + (includeMaybe ? preview.counts.possible_duplicate : 0)
    : 0;

  return (
    <div className="flex flex-col gap-6">
      {/* Step 1: file and account */}
      <div className="grid items-end gap-3 rounded-xl border border-zinc-500/20 p-4 md:grid-cols-4">
        <div>
          <label htmlFor="account" className={labelClass}>
            Account this statement is for
          </label>
          <select
            id="account"
            value={accountId}
            onChange={(e) => {
              setAccountId(e.target.value);
              reset();
            }}
            className={inputClass}
          >
            {accounts.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
                {a.last4 ? ` ••${a.last4}` : ""}
              </option>
            ))}
          </select>
        </div>
        <div className="md:col-span-2">
          <label htmlFor="file" className={labelClass}>
            Statement file (CSV, XLSX, XLS or PDF, up to 10 MB)
          </label>
          <input
            id="file"
            type="file"
            accept=".csv,.xlsx,.xls,.pdf,.txt"
            onChange={(e) => {
              setFile(e.target.files?.[0] ?? null);
              setPassword("");
              setNeedsPassword(false);
              reset();
            }}
            className={inputClass}
          />
        </div>
        <button
          type="button"
          disabled={!file || pending}
          onClick={() => runPreview(false)}
          className={buttonClass}
        >
          {pending && !preview ? "Reading…" : "Preview"}
        </button>
        {(needsPassword || file?.name.toLowerCase().endsWith(".pdf")) && (
          <div className="md:col-span-2">
            <label htmlFor="pdf_password" className={labelClass}>
              PDF password {needsPassword ? "" : "(only if the PDF is locked)"}
            </label>
            <input
              id="pdf_password"
              type="password"
              autoComplete="off"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className={inputClass}
            />
            <p className="mt-1 text-xs text-zinc-500">Used once to open the file, never saved.</p>
          </div>
        )}
      </div>

      {problem && (
        <p
          role="alert"
          className="rounded-md bg-red-500/10 px-3 py-2 text-sm text-red-700 dark:text-red-400"
        >
          {problem.message}
        </p>
      )}

      {/* Step 2: columns */}
      {preview && mapping && (
        <section className="flex flex-col gap-3 rounded-xl border border-zinc-500/20 p-4">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="font-medium">Columns</h2>
            {preview.mapping_source === "saved" && !editing && (
              <>
                <span className="text-sm text-zinc-500">
                  Recognised layout: <strong>{preview.saved_format_name}</strong>
                </span>
                <button
                  type="button"
                  onClick={() => setEditing(true)}
                  className="text-xs text-zinc-500 underline"
                >
                  Change columns
                </button>
              </>
            )}
            {preview.mapping_source === "suggested" && (
              <span className="text-sm text-amber-700 dark:text-amber-400">
                New layout: check our guess below. It is saved when you import, so next time this
                bank&apos;s statements import without asking.
              </span>
            )}
            {preview.mapping_source === "none" && (
              <span className="text-sm text-amber-700 dark:text-amber-400">
                We couldn&apos;t guess the columns. Choose them below.
              </span>
            )}
          </div>
          {editing && (
            <>
              <MappingEditor
                preview={preview}
                mapping={mapping}
                onChange={(m) => {
                  setMapping(m);
                  setDirty(true);
                }}
              />
              <div className="flex flex-wrap items-end gap-3">
                {preview.mapping_source !== "saved" && (
                  <div className="w-72">
                    <label htmlFor="format_name" className={labelClass}>
                      Name this layout (optional)
                    </label>
                    <input
                      id="format_name"
                      placeholder="e.g. HDFC savings CSV"
                      maxLength={100}
                      value={formatName}
                      onChange={(e) => setFormatName(e.target.value)}
                      className={inputClass}
                    />
                  </div>
                )}
                <button
                  type="button"
                  disabled={pending}
                  onClick={() => runPreview(true)}
                  className={secondaryButtonClass}
                >
                  Update preview
                </button>
              </div>
            </>
          )}
        </section>
      )}

      {/* Step 3: rows */}
      {preview && preview.rows.length > 0 && (
        <section className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
            <h2 className="font-medium">
              {preview.rows.length} rows
              {preview.date_from && preview.date_to
                ? ` · ${formatDate(preview.date_from)} – ${formatDate(preview.date_to)}`
                : ""}
            </h2>
            {(Object.keys(STATUS) as RowStatus[]).map((s) =>
              preview.counts[s] ? (
                <span key={s} className={`rounded px-2 py-0.5 text-xs ${STATUS[s].className}`}>
                  {preview.counts[s]} {STATUS[s].label.toLowerCase()}
                </span>
              ) : null,
            )}
          </div>

          <div className="max-h-[28rem] overflow-auto rounded-xl border border-zinc-500/20">
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-background text-left text-xs text-zinc-500">
                <tr>
                  <th className="px-3 py-2">Line</th>
                  <th className="px-3 py-2">Date</th>
                  <th className="px-3 py-2">Description</th>
                  <th className="px-3 py-2">Category</th>
                  <th className="px-3 py-2 text-right">Amount</th>
                  <th className="px-3 py-2">Status</th>
                </tr>
              </thead>
              <tbody>
                {preview.rows.map((r) => (
                  <tr key={r.line} className="border-t border-zinc-500/10 align-top">
                    <td className="px-3 py-2 text-xs text-zinc-500">{r.line}</td>
                    <td className="px-3 py-2 whitespace-nowrap">
                      {r.date ? formatDate(r.date) : "—"}
                    </td>
                    <td className="max-w-80 px-3 py-2 break-words">
                      {r.description}
                      {r.message && (
                        <span className="block text-xs text-red-600 dark:text-red-400">
                          {r.message}
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2 text-xs">
                      {r.status === "error" ? (
                        ""
                      ) : r.category_id ? (
                        labels.get(r.category_id)
                      ) : (
                        <span className="text-zinc-500">Uncategorised</span>
                      )}
                    </td>
                    <td
                      className={`px-3 py-2 text-right whitespace-nowrap tabular-nums ${
                        (r.amount_paise ?? 0) > 0 ? "text-emerald-600 dark:text-emerald-400" : ""
                      }`}
                    >
                      {r.amount_paise === null ? "—" : formatInr(r.amount_paise)}
                    </td>
                    <td className="px-3 py-2">
                      <span
                        className={`rounded px-2 py-0.5 text-xs whitespace-nowrap ${STATUS[r.status].className}`}
                      >
                        {STATUS[r.status].label}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex flex-wrap items-center gap-4">
            {preview.counts.possible_duplicate > 0 && (
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={includeMaybe}
                  onChange={(e) => setIncludeMaybe(e.target.checked)}
                />
                Also import the {preview.counts.possible_duplicate} “maybe typed in already” rows
              </label>
            )}
            <button
              type="button"
              disabled={pending || dirty || toImport === 0}
              onClick={runImport}
              className={buttonClass}
            >
              {pending
                ? "Working…"
                : toImport === 0
                  ? "Nothing new to import"
                  : `Import ${toImport} transaction${toImport === 1 ? "" : "s"}`}
            </button>
            {dirty && (
              <span className="text-xs text-amber-700 dark:text-amber-400">
                Columns changed: update the preview first.
              </span>
            )}
          </div>
        </section>
      )}
      {preview && preview.rows.length === 0 && preview.mapping_source !== "none" && (
        <p className="text-sm text-zinc-500">No transactions found with these columns.</p>
      )}
    </div>
  );
}
