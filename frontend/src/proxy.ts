import { NextResponse, type NextRequest } from "next/server";

import { SESSION_COOKIE } from "@/lib/session";

/**
 * Runs before every page request (Next.js "Proxy", formerly "middleware").
 *
 * A cheap first gate: no session cookie -> go to /login. It does NOT check that the token is
 * valid (that needs the secret); FastAPI checks it on every API call, and an invalid or expired
 * token sends the user to /login from there (see lib/api.ts).
 */
export function proxy(request: NextRequest) {
  if (request.cookies.has(SESSION_COOKIE)) return NextResponse.next();

  const loginUrl = new URL("/login", request.url);
  const wanted = request.nextUrl.pathname + request.nextUrl.search;
  if (wanted !== "/") loginUrl.searchParams.set("next", wanted); // come back here after login
  return NextResponse.redirect(loginUrl);
}

export const config = {
  // Everything except the login page, Next.js internals and static files.
  matcher: ["/((?!login|_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|ico)$).*)"],
};
