import type { ReactNode } from "react";

export function Notice({
  title,
  children,
}: {
  title: string;
  children?: ReactNode;
}) {
  return (
    <main className="mx-auto flex max-w-xl flex-col gap-4 p-8">
      <h1 className="text-2xl font-semibold">{title}</h1>
      {children}
    </main>
  );
}

export function NoEvalPage() {
  return (
    <Notice title="This page does not exist">
      <a className="underline" href="/">
        Back to the home page
      </a>
    </Notice>
  );
}
