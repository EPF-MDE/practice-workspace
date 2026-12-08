import { useMemo } from "react";
import { cn } from "@/lib/utils";

const leavesTheWorkspace = ({ protocol, origin }: HTMLAnchorElement) =>
  /^https?:$/.test(protocol) && origin !== window.location.origin;

function withNewTabs(html: string): string {
  const { body } = new DOMParser().parseFromString(html, "text/html");
  for (const link of body.querySelectorAll("a")) {
    if (!leavesTheWorkspace(link)) continue;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
  }
  return body.innerHTML;
}

export function Html({
  html,
  className,
}: {
  html: string;
  className?: string;
}) {
  const shown = useMemo(() => withNewTabs(html), [html]);
  return (
    <div
      className={cn("content", className)}
      // oxlint-disable-next-line react/no-danger -- the back end renders it with markdown-it, raw HTML disabled, so it holds only what Markdown produces
      dangerouslySetInnerHTML={{ __html: shown }}
    />
  );
}

export function plainText(html: string): string {
  return (
    new DOMParser().parseFromString(html, "text/html").body.textContent ?? ""
  ).trim();
}
