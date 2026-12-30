"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { ApiError, login as apiLogin } from "@/lib/api";
import { SESSION_COOKIE } from "@/lib/session";
import type { FormState } from "@/lib/types";

/** Server Actions: functions the browser can call, but which run only on the Next.js server. */

export async function login(_prev: FormState, formData: FormData): Promise<FormState> {
  const email = String(formData.get("email") ?? "");
  const password = String(formData.get("password") ?? "");

  let session: { token: string; expires_at: string };
  try {
    session = await apiLogin(email, password);
  } catch (e) {
    if (e instanceof ApiError) {
      const message = e.status === 401 ? "Wrong email or password" : e.message;
      return { error: message, values: { email } }; // never send the password back
    }
    throw e;
  }

  // The token goes into an httpOnly cookie on OUR domain: browser JavaScript can't read it,
  // and the browser sends it back automatically on every page request.
  (await cookies()).set(SESSION_COOKIE, session.token, {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    expires: new Date(session.expires_at),
  });
  redirect(safeNext(String(formData.get("next") ?? "")));
}

export async function logout(): Promise<void> {
  // The token is stateless (a signed JWT), so logging out = forgetting it.
  (await cookies()).delete(SESSION_COOKIE);
  redirect("/login");
}

/** Only allow our own paths ("/transactions"), never "//evil.com" or "https://...". */
function safeNext(next: string): string {
  return next.startsWith("/") && !next.startsWith("//") ? next : "/transactions";
}
