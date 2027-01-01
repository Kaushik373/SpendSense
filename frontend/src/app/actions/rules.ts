"use server";

import { revalidatePath } from "next/cache";

import { ApiError, createRule, deleteRule as apiDelete } from "@/lib/api";
import type { FormState, MatchType } from "@/lib/types";

export async function addRule(_prev: FormState, formData: FormData): Promise<FormState> {
  const values = {
    pattern: String(formData.get("pattern") ?? ""),
    match_type: String(formData.get("match_type") ?? "contains"),
    category_id: String(formData.get("category_id") ?? ""),
  };
  try {
    await createRule({
      pattern: values.pattern,
      match_type: values.match_type === "exact" ? "exact" : ("contains" as MatchType),
      category_id: Number(values.category_id),
    });
  } catch (e) {
    if (e instanceof ApiError) return { error: e.message, field: e.field, values };
    throw e;
  }
  revalidatePath("/rules");
  return {};
}

export async function deleteRule(id: number): Promise<void> {
  await apiDelete(id);
  revalidatePath("/rules");
}
