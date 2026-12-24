import type { Browser, Page, TestInfo } from "@playwright/test";
import { INSTRUCTOR_GITHUB_ID } from "../instance";
import { chooseFinishAndSend, theLastScreen } from "./helpers/eval-ending";
import { type GroupName, groupForThisRun } from "./helpers/group-per-run";
import { expect, test } from "./helpers/test";

async function signedIn(browser: Browser, githubId: string | number) {
  const page: Page = await (await browser.newContext()).newPage();
  await page.goto(`/auth/login?github_id=${githubId}`);
  return page;
}

async function post(page: Page, url: string, data: Record<string, unknown>) {
  const response = await page.request.post(url, { data });
  expect(response.ok(), await response.text()).toBe(true);
}

async function onTheSecondQuestion(
  browser: Browser,
  { group, testInfo }: { group: GroupName; testInfo: TestInfo },
  firstAnswer: Record<string, unknown>
) {
  const { name, studentId } = groupForThisRun(group, testInfo, {
    another: true,
  });
  const session = `/api/instructor/groups/${encodeURIComponent(name)}`;
  const instructor = await signedIn(browser, INSTRUCTOR_GITHUB_ID);
  await post(instructor, `${session}/open`, {});
  const student = await signedIn(browser, studentId);
  for (const screen of ["rules", "sample"])
    await post(student, "/api/eval/passed", { screen });
  await post(student, "/api/eval/answer", { number: 1, ...firstAnswer });
  await student.goto("/eval");
  await expect(student.getByTestId("eval-question")).toHaveAttribute(
    "data-number",
    "2"
  );
  return { student, close: () => post(instructor, `${session}/close`, {}) };
}

test("a Student whose session closes before their last question ends on a Can-do, from the answer they sent", async ({
  browser,
}, testInfo) => {
  const answer = "The queue must hold 4,000 loans.";
  const { student, close } = await onTheSecondQuestion(
    browser,
    { group: "Willow", testInfo },
    { text: answer }
  );

  await close();

  const choices = student.getByTestId("eval-choice");
  await expect(choices).toHaveCount(1);
  await expect(choices).toContainText(answer);
  await expect(student.getByTestId("eval-question")).toHaveCount(0);
  await choices.getByRole("button", { name: "Choose this answer" }).click();
  await student.getByRole("button", { name: "Choose another answer" }).click();
  await chooseFinishAndSend(student, choices);
  await theLastScreen(student, answer);
});

test("a Student who only answered I don't know ends without a choice", async ({
  browser,
}, testInfo) => {
  const { student, close } = await onTheSecondQuestion(
    browser,
    { group: "Cedar", testInfo },
    { dont_know: true }
  );

  await close();

  const end = student.getByTestId("eval-end");
  await expect(end).toHaveAttribute("data-screen", "only-dont-know");
  await expect(end.getByRole("heading")).toBeVisible();
  await expect(student.getByTestId("eval-choice")).toHaveCount(0);
  await expect(end.getByRole("button")).toHaveCount(0);
});
