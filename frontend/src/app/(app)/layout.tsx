import Link from "next/link";
import type { ReactNode } from "react";

import { logout } from "@/app/actions/auth";

/**
 * Layout for every logged-in page. "(app)" is a route group: the brackets keep it out of the
 * URL (/transactions, not /app/transactions); it only lets these pages share this layout,
 * while /login stays outside it with no nav bar.
 */
export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <header className="border-b border-zinc-500/20">
        <nav className="mx-auto flex max-w-5xl items-center gap-6 px-6 py-3 text-sm">
          <Link href="/" className="font-semibold tracking-tight">
            SpendSense
          </Link>
          <Link href="/transactions" className="text-zinc-500 hover:text-foreground">
            Transactions
          </Link>
          <Link href="/import" className="text-zinc-500 hover:text-foreground">
            Import
          </Link>
          <Link href="/rules" className="text-zinc-500 hover:text-foreground">
            Rules
          </Link>
          <Link href="/accounts" className="text-zinc-500 hover:text-foreground">
            Accounts
          </Link>
          <form action={logout} className="ml-auto">
            <button type="submit" className="text-zinc-500 hover:text-foreground">
              Log out
            </button>
          </form>
        </nav>
      </header>
      <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-8">{children}</main>
    </>
  );
}
