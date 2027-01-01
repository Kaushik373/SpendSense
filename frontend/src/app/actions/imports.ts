"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import {
  ApiError,
  importStatement,
  previewImport as apiPreview,
  undoImport as apiUndo,
} from "@/lib/api";
import type { ImportPreview } from "@/lib/types";

export type ActionError = { ok: false; error: string; field?: string };
export type PreviewResult = { ok: true; preview: ImportPreview } | ActionError;

// Only these fields are passed on to the backend; anything else in the form is dropped.
const FIELDS = [
  "file",
  "account_id",
  "password",
  "mapping",
  "format_name",
  "include_possible_duplicates",
];

function forward(formData: FormData): FormData {
  const out = new FormData();
  for (const name of FIELDS) {
    const value = formData.get(name);
    if (value !== null && value !== "") out.append(name, value);
  }
  return out;
}

function toError(e: unknown): ActionError {
  if (e instanceof ApiError) return { ok: false, error: e.message, field: e.field };
  throw e;
}

/** Ask the backend what importing this file WOULD do. Nothing is saved. */
export async function previewImport(formData: FormData): Promise<PreviewResult> {
  try {
    return { ok: true, preview: await apiPreview(forward(formData)) };
  } catch (e) {
    return toError(e);
  }
}

/** Import for real, then go to the history page. Returns only on error. */
export async function commitImport(formData: FormData): Promise<ActionError> {
  let id: number;
  try {
    id = (await importStatement(forward(formData))).id;
  } catch (e) {
    return toError(e);
  }
  revalidatePath("/transactions");
  revalidatePath("/import/history");
  redirect(`/import/history?imported=${id}`);
}

export async function undoImport(id: number): Promise<void> {
  await apiUndo(id);
  revalidatePath("/transactions");
  revalidatePath("/import/history");
}
