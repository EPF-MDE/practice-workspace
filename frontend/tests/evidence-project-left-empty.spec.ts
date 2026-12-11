import { expect, test } from "@playwright/test";
import { closing } from "./helpers/closing";
import { signIn } from "./helpers/path";

const BARBARA = 1031;
const FRANCES = 1032;
const NOTE = "Branch c1, folder api/.";

test("with its address left empty, the Evidence Project the roster names is declared with the note, when the Evidence Plan is confirmed", async ({
  page,
}) => {
  await signIn(page, BARBARA);
  await page.goto("/competencies/C1");
  const close = closing(page);
  await close.rate("C1.a", "I understand");
  await close.sendSelfAssessment.click();
  await close.example.fill("The orders timeout.");
  await close.whatToRead.fill(NOTE);
  await expect(close.evidence).toContainText(
    "It is declared with your Evidence Plan when you confirm it"
  );

  await close.confirm.click();

  await expect(close.section.getByTestId("plan-sent")).toContainText(
    "Version 1 confirmed"
  );
  const declared = close.evidence.getByTestId("declared");
  await expect(declared).toContainText(
    "https://github.com/barbara-willow/lendly"
  );
  await expect(declared).toContainText(NOTE);
  await expect(close.whatToRead).toHaveValue("");
});

test("after the Evidence Plan is confirmed, the address left empty, its placeholder names the one the roster names, and a note alone declares it", async ({
  page,
}) => {
  await signIn(page, FRANCES);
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
    /leave it empty for frances-cedar\/skywatch/
  );
  await close.whatToRead.fill(NOTE);
  await close.evidence
    .getByRole("button", { name: "Declare this Evidence Project" })
    .click();

  const declared = close.evidence.getByTestId("declared");
  await expect(declared).toContainText(
    "https://github.com/frances-cedar/skywatch"
  );
  await expect(declared).toContainText(NOTE);
});
