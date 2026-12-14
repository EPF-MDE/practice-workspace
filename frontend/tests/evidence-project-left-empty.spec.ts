import { expect, test } from "./helpers/test";
import { closing } from "./helpers/closing";
import { signIn } from "./helpers/path";
import { studentForThisRun } from "./helpers/student-per-run";

const ANNIE = 1061;
const EVELYN = 1062;
const NOTE = "Branch c1, folder api/.";

test("with its address left empty, the Evidence Project the roster names is declared with the note, when the Evidence Plan is confirmed", async ({
  page,
}, testInfo) => {
  await signIn(page, studentForThisRun(ANNIE, testInfo));
  await page.goto("/competencies/C1");
  const close = closing(page);
  await close.rate("C1.a", "I understand");
  await close.sendSelfAssessment.click();
  await close.example.fill("The orders timeout.");
  await close.whatToRead.fill(NOTE);
  await expect(close.evidence).toContainText(
    "It is declared for C1 with your Evidence Plan when you confirm it"
  );

  await close.confirm.click();

  await expect(close.section.getByTestId("plan-sent")).toContainText(
    "Version 1 confirmed"
  );
  const declared = close.evidence.getByTestId("declared");
  await expect(declared).toContainText(
    "https://github.com/annie-willow/lendly"
  );
  await expect(declared).toContainText(NOTE);
  await expect(close.whatToRead).toHaveValue("");
});

test("after the Evidence Plan is confirmed, the address left empty, its placeholder names the one the roster names, and a note alone declares it", async ({
  page,
}, testInfo) => {
  await signIn(page, studentForThisRun(EVELYN, testInfo));
  await page.goto("/competencies/C1");
  const close = closing(page);
  await close.rate("C1.a", "I understand");
  await close.sendSelfAssessment.click();
  await close.example.fill("The orders timeout.");
  await close.confirm.click();
  await expect(close.section.getByTestId("plan-sent")).toContainText(
    "confirmed"
  );

  await expect(close.url).toHaveAttribute(
    "placeholder",
    /leave it empty for evelyn-cedar\/skywatch/
  );
  await close.whatToRead.fill(NOTE);
  await close.evidence
    .getByRole("button", { name: "Declare this Evidence Project" })
    .click();

  const declared = close.evidence.getByTestId("declared");
  await expect(declared).toContainText(
    "https://github.com/evelyn-cedar/skywatch"
  );
  await expect(declared).toContainText(NOTE);
});
