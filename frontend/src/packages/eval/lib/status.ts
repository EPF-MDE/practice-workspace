import { AxiosError } from "axios";

export const FOLLOW_EVERY_MS = 3_000;

export type Refused = "signed-out" | "not-the-instructor" | "no-eval";

export function refusal(error: unknown): Refused | undefined {
  if (!(error instanceof AxiosError)) return undefined;
  const status = error.response?.status;
  if (status === 401) return "signed-out";
  if (status === 403) return "not-the-instructor";
  if (status === 404) return "no-eval";
  return undefined;
}
