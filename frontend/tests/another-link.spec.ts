import type { Page } from "@playwright/test";
import { expect, test } from "./helpers/test";
import { closing } from "./helpers/closing";
import { chooser, signIn, step } from "./helpers/path";
import { studentForThisRun } from "./helpers/student-per-run";

const JEAN = 1081;
const FOLDER = "https://drive.example/folders/jean-c3?usp=sharing";
const REPOSITORY = "https://github.com/jean/orders";

async function confirmWithALinkOnAnySite(close: ReturnType<typeof closing>) {
  await close.rate("C3.a", "I have done it");
  for (const refused of [
    "",
    "http://drive.example/c3a.mp4",
    "https:///c3a.mp4",
    "https://jean:secret@drive.example/c3a.mp4",
  ]) {
    await close.link("C3.a", refused);
    await expect(close.sendSelfAssessment).toBeDisabled();
  }
  await close.link("C3.a", "https://drive.example/@jean/c3a.mp4");
  await close.rate("C3.b", "I can redo");
  await close.sendSelfAssessment.click();
  await expect(close.section.getByTestId("sa-sent")).toContainText("Version 1");
  await close.example.fill("The dashboard, in the second video.");
  await close.confirm.click();
}

async function expectNotReadHereAtHome(page: Page) {
  await page.goto("/");
  await chooser(page, "C3").click();
  await expect(page.getByTestId("evidence-panel-summary")).toContainText(
    /^Not read here: C3\.a, C3\.b/
  );
}

test("a Student declares a shared folder at a closing step, sees that it is not read here, then changes it for a repository", async ({
  page,
}, testInfo) => {
  await signIn(page, studentForThisRun(JEAN, testInfo));
  await page.goto("/competencies/C3");
  const close = closing(page);
  const panel = step(page, "closing").getByTestId("evidence-panel");

  await expect(
    await close.declare(FOLDER, "index.md first, then the two videos.")
  ).toHaveAttribute("data-status", "not-checkable");
  await confirmWithALinkOnAnySite(close);

  const declared = close.evidence.getByTestId("declared");
  await expect(declared.getByRole("link", { name: FOLDER })).toBeVisible();
  await expect(panel.getByTestId("evidence-panel-project")).toHaveText(FOLDER);
  await expect(close.plan).toHaveValue(
    new RegExp(`Project \\(${FOLDER.replace("?", "\\?")}\\)`)
  );
  await expect(panel.getByTestId("evidence-panel-unavailable")).toBeVisible();
  for (const point of ["C3.a", "C3.b"])
    await expect(close.section.getByTestId(`reading-${point}`)).toHaveAttribute(
      "data-status",
      "not_visible"
    );

  await expectNotReadHereAtHome(page);
  await page.goto("/competencies/C3");

  await close.url.fill(REPOSITORY);
  await close.whatToRead.fill("The README first.");
  await close.evidence
    .getByRole("button", { name: "Change my Evidence Project for C3" })
    .click();

  await expect(declared.getByRole("link", { name: REPOSITORY })).toBeVisible();
  await expect(declared.getByTestId("access")).not.toHaveAttribute(
    "data-status",
    "not-checkable"
  );
  await expect(panel.getByTestId("evidence-panel-project")).not.toHaveText(
    FOLDER
  );
});
