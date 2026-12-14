import type { Browser, Locator, Page, TestInfo } from "@playwright/test";
import { INSTRUCTOR_GITHUB_ID } from "../instance";
import {
  aHeartbeatThatNeverAnswersHoldsNothingUp,
  awayLongEnoughToCount,
  staleHeartbeatLast,
  defocusCounted,
  toTheDefocus,
} from "./helpers/eval-defocus";
import { inTheWindow, readTheRulesAndTryTheSample } from "./helpers/eval-start";
import { expect, test } from "./helpers/test";

const WITH_A_QUESTION_SET = {
  Willow: [1001, 1011, 1041],
  Cedar: [1002, 1012, 1022],
};
const NAMES: Record<number, string> = {
  1001: "Ada Lovelace",
  1011: "Margaret Hamilton",
  1041: "Alan Turing",
  1002: "Grace Hopper",
  1012: "Katherine Johnson",
  1022: "Mary Jackson",
};
const DASHBOARD_FOLLOWS_WITHIN = { timeout: 15_000 };
const WITH_TWO_DASHBOARD_POLLS_MS = 60_000;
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
  const context = await browser.newContext();
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const page: Page = await context.newPage();
  await page.goto(`/auth/login?github_id=${githubId}`);
  return page;
}

async function change(line: Locator, button: string) {
  await line.getByRole("button", { name: button }).click();
}

async function sendAnswer(student: Page, answer: Record<string, string>) {
  const shown = student.getByTestId("eval-question");
  const number = await shown.getAttribute("data-number");
  const asked = await shown.getAttribute("data-asked");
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
    student.locator(
      `[data-testid="eval-question"][data-number="${number}"][data-asked="${asked}"]`
    )
  ).toHaveCount(0);
}

async function leaveTheWindowAndSayWhy(student: Page) {
  await inTheWindow(student, false);
  await student.clock.fastForward("00:30");
  await inTheWindow(student, true);
  const panel = student.getByTestId("eval-defocus-panel");
  await expect(panel).toContainText("You spent 0:30 outside the Eval. Why?");
  await expect(student.getByLabel("Your answer")).toHaveCount(0);
  await panel.getByLabel("Why you left the Eval").fill("Read the docs.");
  await panel.getByRole("button", { name: "Back to the question" }).click();
  await expect(student.getByTestId("eval-defocus")).toHaveAttribute(
    "data-seconds",
    "30"
  );
}

const TYPED = "Typed by hand";
const PASTED_LINK = "https://example.org/pasted";
const SETTLED = "Walked through the queue's length: understood.";

async function pasteAndDropAreBlockedButCopyWorks(student: Page) {
  const yourAnswer = student.getByLabel("Your answer");
  await yourAnswer.fill(TYPED);
  await yourAnswer.press("ControlOrMeta+a");
  await yourAnswer.press("ControlOrMeta+c");
  await expect(student.getByTestId("eval-copy-toast")).toContainText(
    "take a screenshot"
  );
  expect(await student.evaluate(() => navigator.clipboard.readText())).toBe(
    TYPED
  );
  await yourAnswer.press("End");
  await yourAnswer.press("ControlOrMeta+v");
  const dropped = await yourAnswer.evaluate((field) => {
    const data = new DataTransfer();
    data.setData("text/plain", "Dropped");
    const drop = new DragEvent("drop", {
      dataTransfer: data,
      bubbles: true,
      cancelable: true,
    });
    return !field.dispatchEvent(drop);
  });
  expect(dropped).toBe(true);
  await expect(yourAnswer).toHaveValue(TYPED);
  await expect(student.getByTestId("eval-paste-refused")).toContainText(
    "Pasting and dropping text are blocked"
  );
}

async function aLinkIsPasted(student: Page) {
  await student.evaluate(
    (link) => navigator.clipboard.writeText(link),
    PASTED_LINK
  );
  const link = student.getByLabel("Link (optional)");
  await link.click();
  await link.press("ControlOrMeta+v");
  await expect(link).toHaveValue(PASTED_LINK);
}

async function reloadCountsADefocus(student: Page) {
  await student.reload();
  await expect(student.getByTestId("eval-question")).toBeVisible();
  await expect(student.getByLabel("Your answer")).toHaveValue(TYPED);
  await expect(student.getByLabel("Link (optional)")).toHaveValue(PASTED_LINK);
  await expect
    .poll(async () =>
      Number(
        await student.getByTestId("eval-defocus").getAttribute("data-seconds")
      )
    )
    .toBeGreaterThan(30);
}

async function aSecondTabIsRefused(student: Page) {
  const second = await student.context().newPage();
  await second.goto("/eval");
  await expect(second.getByTestId("eval-open-elsewhere")).toContainText(
    "open in another tab"
  );
  await expect(second.getByLabel("Your answer")).toHaveCount(0);
  await second.close();
}

async function defocus(student: Page) {
  await pasteAndDropAreBlockedButCopyWorks(student);
  await aLinkIsPasted(student);
  await leaveTheWindowAndSayWhy(student);
  await aHeartbeatThatNeverAnswersHoldsNothingUp(student);
  await reloadCountsADefocus(student);
  await aSecondTabIsRefused(student);
}

async function sendAfterALinkRefused(student: Page) {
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
}

async function openTheGroup(line: Locator) {
  const state = line.getByTestId("group-session-state");
  await expect(state).not.toHaveText("");
  if ((await state.textContent()) === "Not open") await change(line, "Open");
  if ((await state.textContent()) === "Paused") await change(line, "Resume");
  await expect(state).toHaveText("Open");
}

async function pauseWhileWritingAndAway(student: Page, line: Locator) {
  const yourAnswer = student.getByLabel("Your answer");
  await yourAnswer.fill("Half an answer");
  await expect(student.getByTestId("eval-defocus")).toHaveCount(0);
  await inTheWindow(student, false);
  await awayLongEnoughToCount();
  await change(line, "Pause");
  await expect(line.getByTestId("group-session-state")).toHaveText("Paused");
  await inTheWindow(student, true);
  await expect(yourAnswer).toHaveCount(0);
  await staleHeartbeatLast(student);
  const counted = defocusCounted(student);
  await change(line, "Resume");
  await expect(yourAnswer).toHaveValue("Half an answer");
  await expect(student.getByTestId("eval-defocus")).toBeVisible();
  expect((await counted).seconds_since_back).toBeGreaterThan(0);
}

async function pauseWhileHereThenAway(student: Page, line: Locator) {
  const soFar = student.getByTestId("eval-defocus");
  const before = Number(await soFar.getAttribute("data-seconds"));
  await change(line, "Pause");
  await expect(student.getByTestId("eval-break")).toBeVisible();
  await inTheWindow(student, false);
  await change(line, "Resume");
  await expect(line.getByTestId("group-session-state")).toHaveText("Open");
  await awayLongEnoughToCount();
  const sent = student.waitForRequest(toTheDefocus);
  await inTheWindow(student, true);
  expect((await sent).postDataJSON().seconds).toBeGreaterThan(1);
  await expect(student.getByTestId("eval-question")).toBeVisible();
  await expect
    .poll(async () => Number(await soFar.getAttribute("data-seconds")))
    .toBeGreaterThan(before);
}

async function answerUntil(
  student: Page,
  screen: string,
  answer: Record<string, string>
) {
  const reached = student.getByTestId(screen);
  const followUps: string[] = [];
  while ((await reached.count()) === 0) {
    await expect(
      student.getByTestId("eval-question").or(reached)
    ).toBeVisible();
    if (await reached.count()) break;
    const asked = await student
      .getByTestId("eval-question")
      .getAttribute("data-asked");
    if (asked === "follow-up")
      followUps.push(
        (await student.getByTestId("eval-follow-up-link").textContent()) ?? ""
      );
    await sendAnswer(student, answer);
  }
  return followUps;
}

async function takeTheChangedConstraintToTheEnd(student: Page) {
  const choice = student.getByTestId("eval-changed-constraint-or-finish");
  await expect(choice).toContainText("never counts against you");
  await choice
    .getByRole("button", { name: "Take the changed constraint" })
    .click();
  await expect(student.getByTestId("eval-question-number")).toHaveText(
    "Changed constraint"
  );
  await sendAnswer(student, { text: "I would add a second queue." });
  await expect(student.getByTestId("eval-end")).toBeVisible();
}

async function aDeskNoteKeptThroughARefusal(instructor: Page, detail: Locator) {
  const first = detail.locator(
    '[data-testid="detail-answer"][data-question="1"]'
  );
  await expect(first.getByTestId("detail-to-ask")).not.toBeEmpty();
  await first.getByText("Add a desk note").click();
  const form = first.getByRole("form", { name: "Desk note on this answer" });
  await expect(form.getByLabel("What you asked at the desk")).not.toHaveValue(
    ""
  );
  await form.getByLabel("What settled it").fill(SETTLED);
  const notes = "**/students/*/desk-notes";
  await instructor.route(notes, (route) =>
    route.fulfill({ status: 503, json: { detail: "GitHub did not answer." } })
  );
  await form.getByRole("button", { name: "Save the desk note" }).click();
  await expect(form.getByRole("alert")).toContainText("GitHub did not answer");
  await expect(form.getByLabel("What settled it")).toHaveValue(SETTLED);
  await instructor.unroute(notes);
  await form.getByRole("button", { name: "Save the desk note" }).click();
  await expect(first.getByTestId("desk-note")).toContainText(SETTLED);
  await expect(form.getByLabel("What settled it")).toHaveValue("");
}

async function takeTheBreak(student: Page, line: Locator) {
  const question = student.getByTestId("eval-question");
  await line.getByLabel("Back at").fill("11:15");
  await change(line, "Pause");
  await expect(student.getByTestId("eval-break")).toContainText(
    "Break, back at 11:15"
  );
  await expect(question).toHaveCount(0);
  await change(line, "Resume");
  await expect(question).toBeVisible();
}

async function settleAtTheDesk(
  instructor: Page,
  row: Locator,
  studentId: number
) {
  const name = NAMES[studentId] ?? "";
  const atTheDesk = row.getByRole("button", { name: "At the desk" });
  await atTheDesk.click();
  await expect(atTheDesk).toHaveAttribute("aria-pressed", "true");
  await row.getByRole("button", { name: "Detail" }).click();
  const detail = instructor.getByRole("region", { name: `${name}'s detail` });
  await expect(
    detail.getByRole("button", { name: "At the desk" })
  ).toHaveAttribute("aria-pressed", "true");
  await expect(detail.getByTestId("detail-answer").first()).toContainText(
    "Not a link, then."
  );
  await aDeskNoteKeptThroughARefusal(instructor, detail);
  await detail.getByRole("button", { name: "At the desk" }).click();
  await expect(atTheDesk).toHaveAttribute("aria-pressed", "false");
}

async function expectADebriefNamingNoStudent(line: Locator, studentId: number) {
  const debrief = line.getByRole("region", {
    name: "Most missed points, for the debrief",
  });
  await expect(debrief).toBeVisible();
  await expect(debrief).not.toContainText(NAMES[studentId] ?? "");
}

async function expectTheRowAt(row: Locator, question: string) {
  await expect(row.getByTestId("dashboard-question")).toHaveText(
    question,
    DASHBOARD_FOLLOWS_WITHIN
  );
}

for (const group of Object.keys(WITH_A_QUESTION_SET) as GroupName[]) {
  test(`a Student of ${group} reads the rules, tries the sample question, then goes from the first question, through a blocked paste, a Defocus, a reload keeping the draft, a follow-up, a pause and the changed constraint, to the end screen, then the Instructor settles a point at the desk and reads the debrief`, async ({
    browser,
  }, testInfo) => {
    test.setTimeout(WITH_TWO_DASHBOARD_POLLS_MS);
    const instructor = await signedIn(browser, INSTRUCTOR_GITHUB_ID);
    const line = instructor.getByRole("listitem", { name: `Group ${group}` });
    await openTheGroup(line);

    const studentId = studentForThisRun(group, testInfo);
    const row = line.getByRole("row", { name: NAMES[studentId] });
    await expect(row).toHaveAttribute("data-stage", "not-started");
    const student = await signedIn(browser, studentId);
    await student.clock.install();
    await student.goto("/eval");
    await readTheRulesAndTryTheSample(student, row);
    const question = student.getByTestId("eval-question");
    await expect(question).toHaveAttribute("data-number", "1");
    await expectTheRowAt(row, "Question 1 of 9, C1");
    await expect(student.getByTestId("eval-question-number")).toHaveText(
      "Question 1 of 9"
    );
    await defocus(student);
    await sendAfterALinkRefused(student);
    await expectTheRowAt(row, "Question 2 of 9, C1");
    await expect(row.getByTestId("dashboard-point")).toHaveText([/^1 C1\.b: /]);
    await sendAnswer(student, { dontKnow: "yes" });
    const proof = "https://example.org/my-proof";
    const followUps = await answerUntil(student, "eval-break-next", {
      text: "Because the queue holds them.",
      link: proof,
    });

    await takeTheBreak(student, line);
    await expect(student.getByTestId("eval-question-number")).toHaveText(
      "Question 7 of 9"
    );
    await pauseWhileWritingAndAway(student, line);
    await pauseWhileHereThenAway(student, line);

    followUps.push(
      ...(await answerUntil(student, "eval-changed-constraint-or-finish", {
        text: "I would read the one that harms most.",
        link: proof,
      }))
    );
    expect(new Set(followUps)).toEqual(new Set([proof]));
    await takeTheChangedConstraintToTheEnd(student);
    await settleAtTheDesk(instructor, row, studentId);
    await expectADebriefNamingNoStudent(line, studentId);
  });
}
