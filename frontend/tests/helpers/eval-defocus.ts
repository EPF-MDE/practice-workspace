import type { Page, Request, Route } from "@playwright/test";
import { inTheWindow } from "./eval-start";
import { expect } from "./test";

const HEARTBEAT = "**/api/eval/heartbeat";
const HEARTBEAT_OR_DEFOCUS = /\/api\/eval\/(heartbeat|defocus)$/;
const AWAY_LONG_ENOUGH_TO_COUNT_MS = 1_000;
const COUNTING_WAITS_FOR_THE_PLAIN_ONE_MS = 200;
const PLAIN_WAITS_FOR_THE_COUNTING_ONE_MS = 1_500;

export const toTheDefocus = (request: Request) =>
  request.url().endsWith("/api/eval/defocus");

export async function defocusRecorded(
  instructor: Page,
  { name, studentId }: { name: string; studentId: number }
): Promise<number> {
  const dashboard = await instructor.request.get(
    `/api/instructor/groups/${encodeURIComponent(name)}/dashboard`
  );
  const { rows } = await dashboard.json();
  return rows.find((row: { github_id: number }) => row.github_id === studentId)
    .defocus_seconds;
}

export async function sayWhy(student: Page, reason: string) {
  const panel = student.getByTestId("eval-defocus-panel");
  await expect(student.getByLabel("Your answer")).toHaveCount(0);
  await panel.getByLabel("Why you left the Eval").fill(reason);
  await panel.getByRole("button", { name: "Back to the question" }).click();
  await expect(student.getByLabel("Your answer")).toBeVisible();
  await expect(student.getByText("outside the Eval")).toHaveCount(0);
}

export async function defocusCounted(student: Page) {
  const counted = await student.waitForResponse(
    (response) => toTheDefocus(response.request()) && response.ok()
  );
  return counted.request().postDataJSON();
}

const counts = (request: Request) =>
  toTheDefocus(request) || request.postDataJSON().from_last_heartbeat;

export const awayLongEnoughToCount = () =>
  new Promise<void>((go) => setTimeout(go, AWAY_LONG_ENOUGH_TO_COUNT_MS));

export async function staleHeartbeatLast(student: Page) {
  let plainAnswered = () => {};
  let countDelivered = () => {};
  const answered = new Promise<void>((go) => (plainAnswered = go));
  const delivered = new Promise<void>((go) => (countDelivered = go));
  const within = (p: Promise<void>, ms: number) =>
    Promise.race([p, new Promise<void>((go) => setTimeout(go, ms))]);
  await student.route(HEARTBEAT_OR_DEFOCUS, async (route) => {
    const counting = counts(route.request());
    if (counting) await within(answered, COUNTING_WAITS_FOR_THE_PLAIN_ONE_MS);
    const response = await route.fetch();
    if (!counting) {
      plainAnswered();
      await within(delivered, PLAIN_WAITS_FOR_THE_COUNTING_ONE_MS);
    }
    await route.fulfill({ response });
    if (counting) countDelivered();
  });
}

export async function aHeartbeatThatNeverAnswersHoldsNothingUp(student: Page) {
  let held: Route | undefined;
  await student.route(HEARTBEAT, (route) => {
    if (held) return route.continue();
    held = route;
  });
  await student.clock.fastForward("00:15");
  await expect.poll(() => held !== undefined).toBe(true);
  await inTheWindow(student, false);
  await student.clock.fastForward("00:06");
  await inTheWindow(student, true);
  await student.clock.fastForward("00:10");
  const panel = student.getByTestId("eval-defocus-panel");
  await expect(panel).toContainText("You spent 0:06 outside the Eval. Why?");
  await sayWhy(student, "Checked the time.");
  await held?.abort();
  await student.unroute(HEARTBEAT);
}
