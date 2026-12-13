import { errorMessage } from "@/packages/shared/errorMessage";

export function ErrorAlert({ error }: { error: Error | null }) {
  if (!error) return null;
  return (
    <p role="alert" className="text-sm text-destructive">
      {errorMessage(error)}
    </p>
  );
}
