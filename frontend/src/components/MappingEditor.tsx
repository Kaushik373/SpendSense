"use client";

import { inputClass, labelClass } from "@/components/ui";
import type { AmountMode, ColumnMapping, ImportPreview } from "@/lib/types";

type Props = {
  preview: ImportPreview;
  mapping: ColumnMapping;
  onChange: (mapping: ColumnMapping) => void;
};

const MODES: { value: AmountMode; label: string; hint: string }[] = [
  { value: "debit_credit", label: "Two columns", hint: "Withdrawal | Deposit" },
  { value: "signed", label: "One amount column", hint: "-500.00 / 500.00 or 500.00 Dr" },
  { value: "amount_and_type", label: "Amount + Dr/Cr column", hint: "500.00 | DR" },
];

/**
 * Lets you tell SpendSense which column is which, for a statement layout it hasn't seen.
 * Shows the file's headings and first rows (numbers already masked) so you can check.
 */
export function MappingEditor({ preview, mapping, onChange }: Props) {
  const set = (patch: Partial<ColumnMapping>) => onChange({ ...mapping, ...patch });

  const columnSelect = (
    id: string,
    label: string,
    value: number | null,
    onPick: (v: number | null) => void,
    optional = false,
  ) => (
    <div>
      <label htmlFor={id} className={labelClass}>
        {label}
      </label>
      <select
        id={id}
        value={value ?? ""}
        onChange={(e) => onPick(e.target.value === "" ? null : Number(e.target.value))}
        className={inputClass}
      >
        <option value="">{optional ? "(none)" : "Choose…"}</option>
        {preview.headers.map((h, i) => (
          <option key={i} value={i}>
            {h || `Column ${i + 1}`}
          </option>
        ))}
      </select>
    </div>
  );

  return (
    <div className="flex flex-col gap-4">
      <div className="overflow-x-auto rounded-lg border border-zinc-500/20">
        <table className="w-full text-xs">
          <thead className="bg-zinc-500/10 text-left">
            <tr>
              {preview.headers.map((h, i) => (
                <th key={i} className="px-2 py-1 font-medium whitespace-nowrap">
                  {h || `Column ${i + 1}`}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {preview.sample_rows.map((row, r) => (
              <tr key={r} className="border-t border-zinc-500/10">
                {row.map((cell, c) => (
                  <td key={c} className="max-w-48 truncate px-2 py-1 whitespace-nowrap">
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid gap-3 md:grid-cols-3">
        {columnSelect("map_date", "Date column", mapping.date, (v) => set({ date: v ?? 0 }))}
        {columnSelect("map_desc", "Description column", mapping.description[0] ?? null, (v) =>
          set({ description: v === null ? [] : [v] }),
        )}
        {columnSelect(
          "map_ref",
          "Reference / cheque no. (helps spot duplicates)",
          mapping.reference,
          (v) => set({ reference: v }),
          true,
        )}
      </div>

      <fieldset className="flex flex-col gap-2">
        <legend className={labelClass}>How does the statement show money in and out?</legend>
        <div className="flex flex-wrap gap-4 text-sm">
          {MODES.map((m) => (
            <label key={m.value} className="flex items-center gap-2">
              <input
                type="radio"
                name="amount_mode"
                checked={mapping.amount_mode === m.value}
                onChange={() => set({ amount_mode: m.value })}
              />
              {m.label} <span className="text-xs text-zinc-500">({m.hint})</span>
            </label>
          ))}
        </div>
      </fieldset>

      <div className="grid gap-3 md:grid-cols-3">
        {mapping.amount_mode === "debit_credit" && (
          <>
            {columnSelect("map_debit", "Withdrawal (money out)", mapping.debit, (v) =>
              set({ debit: v }),
            )}
            {columnSelect("map_credit", "Deposit (money in)", mapping.credit, (v) =>
              set({ credit: v }),
            )}
          </>
        )}
        {mapping.amount_mode !== "debit_credit" &&
          columnSelect("map_amount", "Amount", mapping.amount, (v) => set({ amount: v }))}
        {mapping.amount_mode === "amount_and_type" &&
          columnSelect("map_type", "Dr/Cr column", mapping.type_column, (v) =>
            set({ type_column: v }),
          )}
        {mapping.amount_mode === "signed" && (
          <label className="flex items-center gap-2 self-end pb-2 text-sm">
            <input
              type="checkbox"
              checked={!mapping.negative_is_debit}
              onChange={(e) => set({ negative_is_debit: !e.target.checked })}
            />
            Spends are positive numbers (credit card statement)
          </label>
        )}
        <div>
          <label htmlFor="map_date_format" className={labelClass}>
            Date format
          </label>
          <select
            id="map_date_format"
            value={mapping.date_format ?? ""}
            onChange={(e) => set({ date_format: e.target.value || null })}
            className={inputClass}
          >
            <option value="">Detect automatically</option>
            {preview.date_formats.map((f) => (
              <option key={f} value={f}>
                {f
                  .replaceAll("%d", "DD")
                  .replaceAll("%m", "MM")
                  .replaceAll("%Y", "YYYY")
                  .replaceAll("%y", "YY")
                  .replaceAll("%b", "Mon")
                  .replaceAll("%B", "Month")}
              </option>
            ))}
          </select>
        </div>
      </div>
    </div>
  );
}

/** A blank mapping for a layout we could not guess at all. */
export function emptyMapping(): ColumnMapping {
  return {
    date: 0,
    description: [],
    amount_mode: "debit_credit",
    debit: null,
    credit: null,
    amount: null,
    type_column: null,
    negative_is_debit: true,
    reference: null,
    date_format: null,
  };
}
