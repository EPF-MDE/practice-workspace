import type { ReactNode } from "react";

export function Notice({
  title,
  children,
  wide = false,
}: {
  title: string;
  children?: ReactNode;
  wide?: boolean;
}) {
  return (
    <main
      className={`mx-auto flex flex-col gap-4 p-8 ${wide ? "max-w-6xl" : "max-w-xl"}`}
    >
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
