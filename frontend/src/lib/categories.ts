import type { Category } from "@/lib/types";

/** id -> "Food & Dining › Food delivery" (or just the name for a top-level category). */
export function categoryLabels(categories: Category[]): Map<number, string> {
  const byId = new Map(categories.map((c) => [c.id, c]));
  return new Map(
    categories.map((c) => {
      const parent = c.parent_id ? byId.get(c.parent_id) : undefined;
      return [c.id, parent ? `${parent.name} › ${c.name}` : c.name];
    }),
  );
}
