import { expect, test } from "./helpers/test";
import { closing } from "./helpers/closing";
import { signIn } from "./helpers/path";
import { studentForThisRun } from "./helpers/student-per-run";

const JEAN = 1081;
const CHECKS = [
  "exists",
  "on_the_evidence_project",
  "own_work",
  "before_the_reading_day",
];

test("a point rated at the top level shows what could be checked of its link, and never refuses it", async ({
  page,
}, testInfo) => {
  await signIn(page, studentForThisRun(JEAN, testInfo));
  await page.goto("/competencies/C2");
  const close = closing(page);

  await close.rate("C2.a", "I have done it");
  await close.link("C2.a", "https://drive.example/@jean/c2a.mp4");
  await close.sendSelfAssessment.click();
  await expect(close.section.getByTestId("sa-sent")).toContainText("Version 1");

  const check = close.section.getByTestId("link-check-C2.a");
  for (const name of CHECKS)
    await expect(check.getByTestId(`link-check-C2.a-${name}`)).toContainText(
      "not verified"
    );
  await expect(check).not.toContainText("invalid");
  await expect(close.section.getByTestId("link-check-C2.b")).toHaveCount(0);
});
