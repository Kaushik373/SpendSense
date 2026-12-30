"use server";

import { revalidatePath } from "next/cache";

import { ApiError, createAccount, listAccounts, updateAccount } from "@/lib/api";
import type { AccountType, FormState } from "@/lib/types";

export async function addAccount(_prev: FormState, formData: FormData): Promise<FormState> {
  const values = {
    name: String(formData.get("name") ?? ""),
    type: String(formData.get("type") ?? "bank"),
    bank_name: String(formData.get("bank_name") ?? ""),
    last4: String(formData.get("last4") ?? ""),
  };
  try {
    await createAccount({
      name: values.name,
      type: values.type as AccountType,
      bank_name: values.bank_name || null,
      last4: values.last4 || null,
      archived: false,
    });
  } catch (e) {
    if (e instanceof ApiError) return { error: e.message, field: e.field, values };
    throw e;
  }
  revalidatePath("/accounts");
  return {}; // success: empty state clears the form
}

/**
 * Arguments of a Server Action come from the browser and could be tampered with, so we take
 * only the id and re-read the account on the server instead of trusting a whole object.
 */
export async function setArchived(id: number, archived: boolean): Promise<void> {
  const account = (await listAccounts(true)).find((a) => a.id === id);
  if (!account) return;
  await updateAccount(id, {
    name: account.name,
    type: account.type,
    bank_name: account.bank_name,
    last4: account.last4,
    archived,
  });
  revalidatePath("/accounts");
}
