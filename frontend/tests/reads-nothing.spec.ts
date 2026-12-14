import type { Page } from "@playwright/test";
import { expect, test } from "./helpers/test";
import { closing } from "./helpers/closing";
import { chooser, signIn, step } from "./helpers/path";
import { studentForThisRun } from "./helpers/student-per-run";

const IRIS = 5001;
const OLIVE = 5002;

const closingPanel = (page: Page) =>
  step(page, "closing").getByTestId("evidence-panel");

test("on a Course reading nothing until a Student declares, the Evidence panel asks for a declaration, then reads the one declared until it is withdrawn", async ({
  page,
}, testInfo) => {
  await signIn(page, studentForThisRun(IRIS, testInfo));
  await page.goto("/competencies/C1");

  await expect(
    closingPanel(page).getByTestId("evidence-panel-unavailable")
  ).toContainText("You have not declared your Evidence Project yet");
  await expect(
    closingPanel(page).getByTestId("evidence-panel-project")
  ).toHaveCount(0);
  const close = closing(page);
  await expect(close.evidence.getByTestId("nothing-declared")).toBeVisible();
  await expect(
    close.evidence.getByTestId("roster-evidence-project")
  ).toHaveCount(0);

  await expect(
    await close.declare("https://github.com/iris/orchard", "The README first.")
  ).toContainText("Readable");
  await close.rate("C1.a", "Not yet");
  await close.sendSelfAssessment.click();
  await expect(close.section.getByTestId("sa-sent")).toContainText("Version 1");
  await close.example.fill("The tree I planted.");
  await close.confirm.click();
  await expect(close.evidence.getByTestId("declared")).toContainText(
    "https://github.com/iris/orchard"
  );
  await expect(
    closingPanel(page).getByTestId("evidence-panel-project")
  ).toHaveText("iris/orchard");

  await close.evidence
    .getByRole("button", {
      name: "Withdraw it: nothing is read for C1 until you declare another",
    })
    .click();
  await expect(close.evidence.getByTestId("nothing-declared")).toBeVisible();
  await expect(
    closingPanel(page).getByTestId("evidence-panel-unavailable")
  ).toContainText("You have not declared your Evidence Project yet");
});

test("on a Path with no Transfer and no closing Step, the home page leaves them out and sends a question to its last Step", async ({
  page,
}) => {
  await signIn(page, OLIVE);
  await chooser(page, "C2").click();

  await expect(
    page.getByRole("link", { name: /^Open the path/ })
  ).toBeVisible();
  const panel = page.getByTestId("evidence-panel");
  await panel
    .getByRole("button", { name: "My work doesn't show here" })
    .click();
  await panel
    .getByRole("textbox", { name: "Your question on Read" })
    .fill("Where is my work?");
  await panel.getByRole("button", { name: "Send my question" }).click();

  await expect(
    panel.getByRole("list", { name: "Your questions" })
  ).toContainText("Where is my work?");
  await expect(page.getByTestId("home-transfer")).toHaveCount(0);
  await expect(page.getByTestId("home-plan")).toHaveCount(0);
});
