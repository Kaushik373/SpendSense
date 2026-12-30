import { Suspense } from "react";

import { LoginForm } from "@/components/LoginForm";

export default function LoginPage({ searchParams }: PageProps<"/login">) {
  return (
    <main className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center gap-6 p-8">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">SpendSense</h1>
        <p className="text-sm text-zinc-500">Log in to your finances</p>
      </header>
      {/* searchParams is request data, so the part that reads it streams in behind Suspense. */}
      <Suspense>
        <LoginFormWithNext searchParams={searchParams} />
      </Suspense>
    </main>
  );
}

async function LoginFormWithNext({
  searchParams,
}: {
  searchParams: PageProps<"/login">["searchParams"];
}) {
  const next = (await searchParams).next;
  return <LoginForm next={typeof next === "string" ? next : "/transactions"} />;
}
