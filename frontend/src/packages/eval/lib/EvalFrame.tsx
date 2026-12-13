import type { ReactNode } from "react";

export function EvalFrame({
  group,
  children,
}: {
  group: string;
  children: ReactNode;
}) {
  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-6 p-8">
      <h1 className="text-2xl font-semibold">Eval, Group {group}</h1>
      {children}
    </main>
  );
}
