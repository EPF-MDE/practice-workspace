import type { Browser, Locator, Page } from "@playwright/test";
import { INSTRUCTOR_GITHUB_ID } from "../instance";
import {
  aHeartbeatThatNeverAnswersHoldsNothingUp,
  awayLongEnoughToCount,
  staleHeartbeatLast,
  defocusCounted,
  defocusRecorded,
  sayWhy,
  toTheDefocus,
} from "./helpers/eval-defocus";
import { chooseFinishAndSend, theLastScreen } from "./helpers/eval-ending";
import { inTheWindow, readTheRulesAndTryTheSample } from "./helpers/eval-start";
import { type GroupName, groupForThisRun } from "./helpers/group-per-run";
import { expect, test } from "./helpers/test";

const NAMES: Record<GroupName, string> = {
  Willow: "Ada Lovelace",
  Cedar: "Grace Hopper",
};
const IN_PARTS = "Two parts:\n1. Which number decides?\n2. What holds it?";
const DASHBOARD_FOLLOWS_WITHIN = { timeout: 15_000 };
const WITH_TWO_DASHBOARD_POLLS_MS = 60_000;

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

async function fillTheLink(student: Page, link: string) {
  const addALink = student.getByRole("button", { name: "Add a link" });
  if (await addALink.count()) await addALink.click();
  await student.getByLabel("Link (optional)").fill(link);
}

async function sendAnswer(student: Page, answer: Record<string, string>) {
  const shown = student.getByTestId("eval-question");
  const number = await shown.getAttribute("data-number");
  const asked = await shown.getAttribute("data-asked");
  if (answer.dontKnow) {
    await student.getByRole("button", { name: "I don't know" }).click();
  } else {
    if (answer.text) await student.getByLabel("Your answer").fill(answer.text);
    if (answer.link) await fillTheLink(student, answer.link);
    await student.getByRole("button", { name: "Send", exact: true }).click();
  }
  await student.getByRole("button", { name: "Yes, send it" }).click();
  await expect(
    student.getByText("Answer saved.").or(student.getByTestId("eval-end"))
  ).toBeVisible();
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
  await sayWhy(student, "Read the docs.");
}

async function theQuestionStandsAlone(student: Page) {
  await expect(student.getByTestId("eval-question")).toHaveAttribute(
    "data-number",
    "1"
  );
  await expect(student.getByTestId("eval-question-number")).toHaveText(
    "C1, question 1 of 9"
  );
  const heading = student.getByRole("heading", { level: 1 });
  await expect(heading).toHaveText(/^Eval, Group /);
  expect((await heading.boundingBox())?.width).toBeLessThanOrEqual(1);
  const time = student.getByTestId("eval-time");
  await expect(time).toContainText("0 min on C1.");
  await student.clock.fastForward("00:30");
  await expect(time).toContainText("0 min on C1.");
  await student.clock.fastForward("00:30");
  await expect(time).toContainText("1 min on C1.");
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
  await expect(link).toHaveCount(0);
  await student.getByRole("button", { name: "Add a link" }).click();
  await expect(link).toBeFocused();
  await link.press("ControlOrMeta+v");
  await expect(link).toHaveValue(PASTED_LINK);
}

type Recorded = () => Promise<number>;

async function reloadCountsADefocus(student: Page, recorded: Recorded) {
  const before = await recorded();
  await student.reload();
  await expect(student.getByTestId("eval-question")).toBeVisible();
  await expect(student.getByLabel("Your answer")).toHaveValue(TYPED);
  await expect(student.getByLabel("Link (optional)")).toHaveValue(PASTED_LINK);
  await expect.poll(recorded).toBeGreaterThan(before);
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

async function defocus(student: Page, recorded: Recorded) {
  await pasteAndDropAreBlockedButCopyWorks(student);
  await aLinkIsPasted(student);
  await leaveTheWindowAndSayWhy(student);
  expect(await recorded()).toBe(30);
  await aHeartbeatThatNeverAnswersHoldsNothingUp(student);
  expect(await recorded()).toBe(36);
  await reloadCountsADefocus(student, recorded);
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

async function endOnACanDo(student: Page) {
  const choices = student.getByTestId("eval-choice");
  await expect(choices).toHaveCount(8);
  await expect(student.locator('[data-number="2"]')).toHaveCount(0);
  await chooseFinishAndSend(student, choices.first());
  await theLastScreen(student, "Not a link, then.");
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
  await inTheWindow(student, false);
  await student.clock.fastForward("00:10");
  await change(line, "Pause");
  await expect(line.getByTestId("group-session-state")).toHaveText("Paused");
  await inTheWindow(student, true);
  await expect(yourAnswer).toHaveCount(0);
  await staleHeartbeatLast(student);
  const counted = defocusCounted(student);
  await change(line, "Resume");
  expect((await counted).seconds_since_back).toBeGreaterThan(0);
  await sayWhy(student, "Took the break early.");
  await expect(yourAnswer).toHaveValue("Half an answer");
}

async function pauseWhileHereThenAway(
  student: Page,
  line: Locator,
  recorded: Recorded
) {
  const before = await recorded();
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
  await expect.poll(recorded).toBeGreaterThan(before);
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

async function withNumberedParts(instructor: Page) {
  await instructor.route(
    "**/api/instructor/groups/*/students/*",
    async (route) => {
      const response = await route.fetch();
      const detail = await response.json();
      const [first] = detail.answers;
      first.wording = IN_PARTS;
      first.to_ask_at_the_desk = IN_PARTS;
      for (const { follow_up: followUp } of detail.answers)
        if (followUp) followUp.wording = IN_PARTS;
      await route.fulfill({ response, json: detail });
    }
  );
}

async function expectEachPartOnItsLine(detail: Locator) {
  for (const onDemand of await detail.getByText(/^The whole question/).all())
    await onDemand.click();
  const first = detail.getByTestId("detail-answer").first();
  await expect
    .poll(async () => (await first.innerText()).split(IN_PARTS).length - 1)
    .toBe(2);
  await expect
    .poll(async () => (await detail.innerText()).split(IN_PARTS).length - 1)
    .toBeGreaterThan(2);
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

async function settleAtTheDesk(instructor: Page, row: Locator, name: string) {
  const atTheDesk = row.getByRole("button", { name: "At the desk" });
  await atTheDesk.click();
  await expect(atTheDesk).toHaveAttribute("aria-pressed", "true");
  await withNumberedParts(instructor);
  await row.getByRole("button", { name: "Detail" }).click();
  const detail = instructor.getByRole("region", { name: `${name}'s detail` });
  await expect(
    detail.getByRole("button", { name: "At the desk" })
  ).toHaveAttribute("aria-pressed", "true");
  await expect(detail.getByTestId("detail-answer").first()).toContainText(
    "Not a link, then."
  );
  await expectEachPartOnItsLine(detail);
  await aDeskNoteKeptThroughARefusal(instructor, detail);
  await detail.getByRole("button", { name: "At the desk" }).click();
  await expect(atTheDesk).toHaveAttribute("aria-pressed", "false");
}

async function expectADebriefNamingNoStudent(line: Locator, name: string) {
  const debrief = line.getByRole("region", {
    name: "Most missed points, for the debrief",
  });
  await expect(debrief).toBeVisible();
  await expect(debrief).not.toContainText(name);
  await debrief
    .getByRole("link", { name: "The levels per point, to show the Group" })
    .click();
  const page = line.page();
  await expect(
    page.getByRole("heading", { level: 1, name: /the levels per point$/ })
  ).toBeVisible();
  await expect(page.getByTestId("debrief-view-proposed")).toHaveText(
    "Levels proposed by AI, not yet validated by the Instructor."
  );
  await expect(page.getByTestId("debrief-view-point").first()).toBeVisible();
  await expect(page.locator("main")).not.toContainText(name);
}

async function expectTheRowAt(row: Locator, question: string) {
  await expect(row.getByTestId("dashboard-question")).toHaveText(
    question,
    DASHBOARD_FOLLOWS_WITHIN
  );
}

for (const group of Object.keys(NAMES) as GroupName[]) {
  test(`a Student of ${group} reads the rules, tries the sample question, then goes from the first question, through a blocked paste, a Defocus, a reload keeping the draft, a follow-up, and a pause, to their Can-do, then the Instructor settles a point at the desk and reads the debrief`, async ({
    browser,
  }, testInfo) => {
    test.setTimeout(WITH_TWO_DASHBOARD_POLLS_MS);
    const instructor = await signedIn(browser, INSTRUCTOR_GITHUB_ID);
    const ofThisRun = groupForThisRun(group, testInfo);
    const { name, studentId } = ofThisRun;
    const recorded = () => defocusRecorded(instructor, ofThisRun);
    const line = instructor.getByRole("listitem", {
      name: `Group ${name}`,
      exact: true,
    });
    await openTheGroup(line);
    await line.getByText("Every Student", { exact: true }).click();

    const row = line.getByRole("row", { name: NAMES[group] });
    await expect(row).toHaveAttribute("data-stage", "not-started");
    const student = await signedIn(browser, studentId);
    await student.clock.install();
    await student.goto("/eval");
    await readTheRulesAndTryTheSample(student, row);
    await expectTheRowAt(row, "Question 1 of 9, C1");
    await theQuestionStandsAlone(student);
    await defocus(student, recorded);
    await sendAfterALinkRefused(student);
    await expectTheRowAt(row, "Question 2 of 9, C1");
    await expect(row.getByTestId("dashboard-point")).toHaveText([/^1 C1\.b: /]);
    await expect(student.getByLabel("Link (optional)")).toBeVisible();
    await sendAnswer(student, { dontKnow: "yes" });
    const proof = "https://example.org/my-proof";
    const followUps = await answerUntil(student, "eval-break-next", {
      text: "Because the queue holds them.",
      link: proof,
    });

    await takeTheBreak(student, line);
    await expect(student.getByTestId("eval-question-number")).toHaveText(
      "C3, question 7 of 9"
    );
    await pauseWhileWritingAndAway(student, line);
    await pauseWhileHereThenAway(student, line, recorded);

    followUps.push(
      ...(await answerUntil(student, "eval-end", {
        text: "I would read the one that harms most.",
        link: proof,
      }))
    );
    expect(new Set(followUps)).toEqual(new Set([proof]));
    await endOnACanDo(student);
    await settleAtTheDesk(instructor, row, NAMES[group]);
    await expectADebriefNamingNoStudent(line, NAMES[group]);
  });
}
