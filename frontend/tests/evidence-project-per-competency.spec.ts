import type { Page } from "@playwright/test";
import { expect, test } from "./helpers/test";
import { closing } from "./helpers/closing";
import { signIn } from "./helpers/path";
import { studentForThisRun } from "./helpers/student-per-run";

const LISE = 1071;
const A = "https://github.com/lise/orders";
const B = "https://github.com/lise/pipeline";
const ORDERS = "The orders service, branch main.";
const PIPELINE = "The pipeline in .github/workflows.";
const ORDERS_FOR_C2 = "The orders service's ruleset.";

async function confirmPlan(page: Page, competency: string, point: string) {
  await page.goto(`/competencies/${competency}`);
  const close = closing(page);
  await close.rate(point, "I understand");
  await close.sendSelfAssessment.click();
  await expect(close.section.getByTestId("sa-sent")).toContainText("Version 1");
  await close.example.fill("The orders timeout.");
  return close;
}

type Declared = { competency: string; address: string; note: string };

async function declareInThePanel(
  page: Page,
  { competency, address, note }: Declared
) {
  const close = closing(page);
  await close.url.fill(address);
  await close.whatToRead.fill(note);
  await close.evidence
    .getByRole("button", {
      name: new RegExp(`Evidence Project for ${competency}$`),
    })
    .click();
  await expect(close.whatToRead).toHaveValue("");
}

async function expectDeclared(
  page: Page,
  { competency, address, note }: Declared
) {
  await page.goto(`/competencies/${competency}`);
  const declared = closing(page).evidence.getByTestId("declared");
  await expect(declared).toContainText(
    `For ${competency}, the Reading Day reads ${address}`
  );
  await expect(declared).toContainText(`What to read: ${note}`);
  await expect(declared.getByTestId("for-every-competency")).toHaveCount(0);
}

test("each Competency keeps the Evidence Project declared for it, and changing one leaves the others as they were", async ({
  page,
}, testInfo) => {
  await signIn(page, studentForThisRun(LISE, testInfo));
  const c1Orders = { competency: "C1", address: A, note: ORDERS };
  const c2Pipeline = { competency: "C2", address: B, note: PIPELINE };
  const c2Orders = { competency: "C2", address: A, note: ORDERS_FOR_C2 };
  const c1 = await confirmPlan(page, "C1", "C1.a");
  await c1.confirm.click();
  await expect(c1.section.getByTestId("plan-sent")).toContainText("confirmed");
  await declareInThePanel(page, c1Orders);

  const c2 = await confirmPlan(page, "C2", "C2.a");
  await expect(
    c2.evidence.getByTestId("roster-evidence-project")
  ).toContainText("Nothing else declared for C2");
  await c2.confirm.click();
  await expect(c2.section.getByTestId("plan-sent")).toContainText("confirmed");
  await declareInThePanel(page, c2Pipeline);

  await page.reload();
  await expectDeclared(page, c1Orders);
  await expectDeclared(page, c2Pipeline);

  await declareInThePanel(page, c2Orders);

  await expectDeclared(page, c2Orders);
  await expectDeclared(page, c1Orders);
  await page.goto("/competencies/C3");
  await expect(
    closing(page).evidence.getByTestId("roster-evidence-project")
  ).toContainText("lise-willow/lendly");
});
