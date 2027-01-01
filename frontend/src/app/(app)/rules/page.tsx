import { Suspense } from "react";

import { DeleteRuleButton } from "@/components/DeleteRuleButton";
import { RuleForm } from "@/components/RuleForm";
import { listCategories, listRules } from "@/lib/api";
import { categoryLabels } from "@/lib/categories";

export default function RulesPage() {
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Category rules</h1>
        <p className="text-sm text-zinc-500">
          Imported rows are categorised by these rules, matching whole words. Your rules win over
          the built-in ones; a longer pattern wins over a shorter one.
        </p>
      </div>
      <Suspense fallback={<p className="text-sm text-zinc-500">Loading rules…</p>}>
        <Rules />
      </Suspense>
    </div>
  );
}

async function Rules() {
  const [rules, categories] = await Promise.all([listRules(), listCategories()]);
  const labels = categoryLabels(categories);
  const options = categories
    .map((c) => ({ id: c.id, label: labels.get(c.id) ?? c.name }))
    .sort((a, b) => a.label.localeCompare(b.label));
  const mine = rules.filter((r) => !r.is_default);
  const builtIn = rules.filter((r) => r.is_default);

  return (
    <>
      <RuleForm categories={options} />
      <section className="flex flex-col gap-2">
        <h2 className="font-medium">Your rules</h2>
        {mine.length === 0 ? (
          <p className="text-sm text-zinc-500">None yet.</p>
        ) : (
          <ul className="divide-y divide-zinc-500/10 rounded-xl border border-zinc-500/20">
            {mine.map((r) => (
              <li key={r.id} className="flex items-center gap-4 px-4 py-2 text-sm">
                <span className="flex-1">
                  <strong>{r.pattern}</strong>
                  {r.match_type === "exact" && (
                    <span className="text-xs text-zinc-500"> (exact)</span>
                  )}
                  <span className="text-zinc-500"> → {labels.get(r.category_id)}</span>
                </span>
                <DeleteRuleButton id={r.id} pattern={r.pattern} />
              </li>
            ))}
          </ul>
        )}
      </section>
      <details className="rounded-xl border border-zinc-500/20 p-4 text-sm">
        <summary className="cursor-pointer font-medium">Built-in rules ({builtIn.length})</summary>
        <ul className="mt-3 grid gap-1 md:grid-cols-2">
          {builtIn.map((r) => (
            <li key={r.id}>
              {r.pattern} <span className="text-zinc-500">→ {labels.get(r.category_id)}</span>
            </li>
          ))}
        </ul>
      </details>
    </>
  );
}
