import type { Browser, Locator, Page, TestInfo } from "@playwright/test";
import { INSTRUCTOR_GITHUB_ID } from "../instance";
import { expect, test } from "./helpers/test";

const WITH_A_QUESTION_SET = {
  Willow: [1001, 1011, 1041],
  Cedar: [1002, 1012, 1022],
};
type GroupName = keyof typeof WITH_A_QUESTION_SET;

function studentForThisRun(group: GroupName, testInfo: TestInfo) {
  const run =
    testInfo.repeatEachIndex * (testInfo.project.retries + 1) + testInfo.retry;
  const chosen = WITH_A_QUESTION_SET[group][run];
  if (!chosen)
    throw new Error(
      `Run ${run} has no Student of ${group} left with a question set and no answer`
    );
  return chosen;
}

async function signedIn(browser: Browser, githubId: string | number) {
  const page: Page = await (await browser.newContext()).newPage();
  await page.goto(`/auth/login?github_id=${githubId}`);
  return page;
}

async function change(line: Locator, button: string) {
  await line.getByRole("button", { name: button }).click();
}

async function sendAnswer(student: Page, answer: Record<string, string>) {
  const number = await student
    .getByTestId("eval-question")
    .getAttribute("data-number");
  if (answer.dontKnow) {
    await student.getByRole("button", { name: "I don't know" }).click();
  } else {
    if (answer.text) await student.getByLabel("Your answer").fill(answer.text);
    if (answer.link)
      await student.getByLabel("Link (optional)").fill(answer.link);
    await student.getByRole("button", { name: "Send", exact: true }).click();
  }
  await student.getByRole("button", { name: "Yes, send it" }).click();
  await expect(student.getByText("Answer saved.")).toBeVisible();
  await expect(
    student.locator(`[data-testid="eval-question"][data-number="${number}"]`)
  ).toHaveCount(0);
}

async function openTheGroup(line: Locator) {
  const state = line.getByTestId("group-session-state");
  await expect(state).not.toHaveText("");
  if ((await state.textContent()) === "Not open") await change(line, "Open");
  if ((await state.textContent()) === "Paused") await change(line, "Resume");
  await expect(state).toHaveText("Open");
}

async function pauseWhileWriting(student: Page, line: Locator) {
  const yourAnswer = student.getByLabel("Your answer");
  await yourAnswer.fill("Half an answer");
  await change(line, "Pause");
  await expect(yourAnswer).toHaveCount(0);
  await change(line, "Resume");
  await expect(yourAnswer).toHaveValue("Half an answer");
}

async function answerUntil(student: Page, screen: string, text: string) {
  const reached = student.getByTestId(screen);
  while ((await reached.count()) === 0) {
    await expect(
      student.getByTestId("eval-question").or(reached)
    ).toBeVisible();
    if (await reached.count()) break;
    await sendAnswer(student, { text });
  }
}

for (const group of Object.keys(WITH_A_QUESTION_SET) as GroupName[]) {
  test(`a Student of ${group} goes from the first question to the end screen, with a pause and a resume`, async ({
    browser,
  }, testInfo) => {
    const instructor = await signedIn(browser, INSTRUCTOR_GITHUB_ID);
    const line = instructor.getByRole("listitem", { name: `Group ${group}` });
    await openTheGroup(line);

    const student = await signedIn(browser, studentForThisRun(group, testInfo));
    await student.goto("/eval");
    const question = student.getByTestId("eval-question");
    await expect(question).toHaveAttribute("data-number", "1");
    await expect(student.getByTestId("eval-question-number")).toHaveText(
      "Question 1 of 9"
    );

    await student.getByLabel("Your answer").fill("Not a link, then.");
    await student.getByLabel("Link (optional)").fill("github.com/me");
    await student.getByRole("button", { name: "Send", exact: true }).click();
    await student.getByRole("button", { name: "Yes, send it" }).click();
    await expect(student.getByRole("alert")).toContainText("https");
    await expect(student.getByLabel("Your answer")).toHaveValue(
      "Not a link, then."
    );
    await student.getByLabel("Link (optional)").fill("https://example.org/me");
    await sendAnswer(student, {});
    await sendAnswer(student, { dontKnow: "yes" });
    await answerUntil(
      student,
      "eval-break-next",
      "Because the queue holds them."
    );

    await line.getByLabel("Back at").fill("11:15");
    await change(line, "Pause");
    await expect(student.getByTestId("eval-break")).toContainText(
      "Break, back at 11:15"
    );
    await expect(question).toHaveCount(0);
    await change(line, "Resume");
    await expect(question).toBeVisible();
    await expect(student.getByTestId("eval-question-number")).toHaveText(
      "Question 7 of 9"
    );
    await pauseWhileWriting(student, line);

    await answerUntil(
      student,
      "eval-end",
      "I would read the one that harms most."
    );
    await expect(student.getByTestId("eval-end")).toBeVisible();
  });
}
