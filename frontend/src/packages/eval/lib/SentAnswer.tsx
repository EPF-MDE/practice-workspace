import type { SentOut } from "@/client";
import { cn } from "@/lib/utils";

export function SentAnswer({
  sent,
  startOnly = false,
  className,
}: {
  sent: SentOut[];
  startOnly?: boolean;
  className?: string;
}) {
  return (
    <blockquote
      className={cn("flex flex-col gap-3 border-l-2 pl-4", className)}
    >
      {sent.map(({ follow_up, text, link }) => (
        <div key={String(follow_up)} className="flex flex-col gap-1">
          <p
            className={cn(
              "wrap-anywhere",
              startOnly ? "line-clamp-4" : "whitespace-pre-line"
            )}
          >
            {text}
          </p>
          {link && (
            <a
              href={link}
              target="_blank"
              rel="noreferrer"
              className="text-sm break-all text-muted-foreground underline"
            >
              {link}
            </a>
          )}
        </div>
      ))}
    </blockquote>
  );
}
