"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import {
  ApiError,
  createTransaction,
  deleteTransaction as apiDelete,
  updateTransaction,
  type TransactionBody,
} from "@/lib/api";
import type { FormState } from "@/lib/types";

/** Create (id = null) or update a transaction from the form. Rules are checked by the backend. */
export async function saveTransaction(
  id: number | null,
  _prev: FormState,
  formData: FormData,
): Promise<FormState> {
  const values = Object.fromEntries(
    [...formData.entries()].map(([k, v]) => [k, String(v)]),
  ) as Record<string, string>;

  const body: TransactionBody = {
    account_id: Number(values.account_id),
    category_id: values.category_id ? Number(values.category_id) : null,
    date: values.date,
    amount: values.amount, // sent as text: the backend parses it exactly into paise
    direction: values.direction === "in" ? "in" : "out",
    description: values.description ?? "",
    payment_method: values.payment_method,
    note: values.note || null,
  };

  try {
    if (id === null) await createTransaction(body);
    else await updateTransaction(id, body);
  } catch (e) {
    if (e instanceof ApiError) return { error: e.message, field: e.field, values };
    throw e;
  }
  redirect("/transactions");
}

export async function deleteTransaction(id: number): Promise<void> {
  await apiDelete(id);
  revalidatePath("/transactions"); // re-render the list without the deleted row
}
