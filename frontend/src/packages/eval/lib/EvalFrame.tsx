import type { ReactNode } from "react";

export function EvalFrame({
  group,
  children,
}: {
  group: string;
  children: ReactNode;
}) {
  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-8 sm:px-8">
      <h1 className="sr-only">Eval, Group {group}</h1>
      {children}
    </main>
  );
}
