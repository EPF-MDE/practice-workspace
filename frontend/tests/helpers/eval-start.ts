import type { Locator, Page } from "@playwright/test";
import { expect } from "./test";

const EVIDENCE_PROJECT = "https://github.com/me/my-evidence-project";

export async function inTheWindow(student: Page, there: boolean) {
  await student.evaluate((visible) => {
    Object.defineProperty(document, "visibilityState", {
      configurable: true,
      get: () => (visible ? "visible" : "hidden"),
    });
    window.dispatchEvent(new Event(visible ? "focus" : "blur"));
    document.dispatchEvent(new Event("visibilitychange"));
  }, there);
}

async function theRules(student: Page, row: Locator) {
  const rules = student.getByTestId("eval-rules");
  await expect(rules).toContainText("Every resource is allowed");
  await expect(rules).toContainText(
    "The AI provider may not keep what it reads"
  );
  await expect(student.getByTestId("eval-question")).toHaveCount(0);
  await expect(row).toHaveAttribute("data-stage", "not-started");
  await rules.getByRole("button", { name: "I have read the rules" }).click();
}

async function expectDone(tasks: Locator, done: string[]) {
  await expect(tasks).toHaveCount(3);
  for (const [index, isDone] of done.entries())
    await expect(tasks.nth(index)).toHaveAttribute("data-done", isDone);
}

async function theSample(student: Page, row: Locator) {
  const sample = student.getByTestId("eval-sample");
  const tasks = sample.getByTestId("eval-sample-task");
  const start = sample.getByRole("button", { name: "Start my first question" });
  await expect(student.getByTestId("eval-question-number")).toHaveText(
    "Sample question"
  );
  await expectDone(tasks, ["false", "false", "false"]);
  await expect(start).toBeDisabled();

  await student.evaluate(
    (link) => navigator.clipboard.writeText(link),
    EVIDENCE_PROJECT
  );
  const link = sample.getByLabel("Link (optional)");
  await link.click();
  await link.press("ControlOrMeta+v");
  await expect(link).toHaveValue(EVIDENCE_PROJECT);
  await expectDone(tasks, ["true", "false", "false"]);

  const answer = sample.getByLabel("Your answer");
  await answer.click();
  await answer.press("ControlOrMeta+v");
  await expect(answer).toHaveValue("");
  await expect(sample.getByTestId("eval-paste-refused")).toBeVisible();
  await expectDone(tasks, ["true", "true", "false"]);

  await inTheWindow(student, false);
  await student.clock.fastForward("00:10");
  await inTheWindow(student, true);
  const panel = student.getByTestId("eval-defocus-panel");
  await expect(panel).toContainText("You spent 0:10 outside the Eval. Why?");
  await panel.getByLabel("Why you left the Eval").fill("Trying it out.");
  await panel.getByRole("button", { name: "Back to the question" }).click();
  await expectDone(tasks, ["true", "true", "true"]);
  await expect(link).toHaveValue(EVIDENCE_PROJECT);

  await expect(row).toHaveAttribute("data-stage", "not-started");
  await start.click();
}

export async function readTheRulesAndTryTheSample(student: Page, row: Locator) {
  await theRules(student, row);
  await theSample(student, row);
}
