import { expect, test } from "@playwright/test";
import type { CompetencyPage } from "../src/client";
import { choose, openCompetency, signIn, step } from "./helpers/path";
import { rewriteResponse } from "./helpers/rewrite";
import { studentForThisRun } from "./helpers/student-per-run";

const JOAN = 1043;
const ANNIE = 1061;

test("a Competency Check can be sent only once every field is answered, and the page names what is missing", async ({
  page,
}, testInfo) => {
  await signIn(page, studentForThisRun(JOAN, testInfo));
  await openCompetency(page, "C3");
  const section = step(page, "rank-the-errors");
  const send = section.getByRole("button", { name: "Send my answer" });
  const missing = section.getByTestId("unanswered");

  await expect(send).toBeDisabled();
  await expect(missing).toHaveText(
    "A Competency Check is sent once: answer every field before you send it."
  );

  await section.locator('[name="ranking"]').fill("Z, then X, then Y");
  await section.locator('[name="why"]').fill("   ");
  await expect(send).toBeDisabled();
  await expect(missing).toContainText("Still to answer:");
  await expect(missing).toContainText("Why that order?");
  await expect(missing).toContainText("Which error would you watch next week?");
  await expect(missing).not.toContainText("Your ranking");

  await choose(section, "Which error would you watch next week?", "Z");
  await expect(missing).toContainText("Why that order?");
  await expect(missing).not.toContainText("Which error");
  await expect(send).toBeDisabled();

  await section.locator('[name="why"]').fill("Harm to each reader first.");
  await expect(missing).toHaveCount(0);
  await send.click();
  await expect(section.getByTestId("sent")).toContainText("Version 1");
});

test("a Step without a Competency Check is sent with one of its fields answered", async ({
  page,
}, testInfo) => {
  await signIn(page, studentForThisRun(JOAN, testInfo));
  await openCompetency(page, "C1");
  const section = step(page, "estimate-the-load");
  await expect(section.locator('[name="step-1"]')).toBeVisible();
  const send = section.getByRole("button", { name: "Send my answer" });

  await section
    .locator('[name="sentence"]')
    .fill("A reader's answer is at most 5 seconds away");
  await expect(send).toBeEnabled();
  await expect(section.getByTestId("unanswered")).toHaveCount(0);
});

test("once the workspace has closed, a Competency Check left unsent says nothing of its missing fields", async ({
  page,
}) => {
  await rewriteResponse<CompetencyPage>(
    page,
    "**/api/competencies/C3",
    (competency) => {
      competency.closed = true;
    }
  );
  await signIn(page, ANNIE);
  await openCompetency(page, "C3");
  const section = step(page, "rank-the-errors");

  await expect(
    section.getByRole("button", { name: "Send my answer" })
  ).toBeDisabled();
  await expect(section.getByTestId("unanswered")).toHaveCount(0);
});
