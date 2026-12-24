import type { Browser, Locator, Page, TestInfo } from "@playwright/test";
import { INSTRUCTOR_GITHUB_ID } from "../instance";
import { type GroupName, groupForThisRun } from "./helpers/group-per-run";
import { expect, test } from "./helpers/test";

const PROPOSALS_ARRIVE_WITHIN = { timeout: 45_000 };
const WITH_ITS_PROPOSALS_MS = 90_000;
const A_LONG_DEFOCUS_S = 200;
const AS_DONE = "It names the evidence, and where it shows.";
const NEARLY_AS_DONE =
  "It applies to my Evidence Project: it names the evidence and shows it.";
const OFF_THE_POINT = "I would ask a friend.";
const PROOF = "https://example.org/my-proof";
const NOBODY = "Nobody to call: no answer is waiting for a proposal.";

type Sent = {
  number: number;
  text: string;
  follow_up?: boolean;
  link?: string;
  defocusSeconds?: number;
};

async function signedIn(browser: Browser, githubId: string | number) {
  const page: Page = await (await browser.newContext()).newPage();
  await page.goto(`/auth/login?github_id=${githubId}`);
  return page;
}

async function post(page: Page, path: string, data: object) {
  const response = await page.request.post(path, { data });
  expect(response.ok(), await response.text()).toBe(true);
}

async function sends(browser: Browser, studentId: number, answers: Sent[]) {
  const student = await signedIn(browser, studentId);
  const page = "this-page";
  for (const screen of ["rules", "sample"])
    await post(student, "/api/eval/passed", { screen });
  for (const { defocusSeconds, ...answer } of answers) {
    await student.request.get("/api/eval/question");
    if (defocusSeconds) {
      const away = { seconds: defocusSeconds, seconds_since_back: 0, page };
      await post(student, "/api/eval/defocus", away);
      const reason = "Read the docs.";
      await post(student, "/api/eval/defocus/reason", { reason, page });
    }
    await post(student, "/api/eval/answer", answer);
  }
}

async function openedGroup(browser: Browser, of: GroupName, info: TestInfo) {
  const instructor = await signedIn(browser, INSTRUCTOR_GITHUB_ID);
  const { name, studentId } = groupForThisRun(of, info);
  const line = instructor.getByRole("listitem", {
    name: `Group ${name}`,
    exact: true,
  });
  await line.getByRole("button", { name: "Open", exact: true }).click();
  await expect(line.getByTestId("nobody-to-call")).toHaveText(NOBODY);
  return { instructor, line, studentId };
}

const answerTo = (detail: Locator, question: number) =>
  detail.locator(`[data-testid="detail-answer"][data-question="${question}"]`);

async function saveADeskNote(answer: Locator, settledBy: string) {
  await answer.getByLabel("What settled it").fill(settledBy);
  await answer.getByRole("button", { name: "Save the desk note" }).click();
  await expect(answer.getByTestId("desk-note")).toContainText(settledBy);
}

async function goesToTheDeskAndBack(line: Locator, called: Locator) {
  const there = line.getByRole("list", { name: "At the desk" });
  await expect(there).toHaveCount(0);
  await called.getByRole("button", { name: "At the desk" }).click();
  const grace = there.getByRole("listitem", { name: "Grace Hopper" });
  await expect(grace).toContainText("after a long Defocus");
  await expect(line.getByTestId("nobody-to-call")).toBeVisible();
  await grace.getByRole("button", { name: "At the desk" }).click();
  await expect(there).toHaveCount(0);
  await expect(called).toBeVisible();
}

test("the Call list says who to call and why, follows the Student to the desk and back, and each desk note settles one answer", async ({
  browser,
}, testInfo) => {
  test.setTimeout(WITH_ITS_PROPOSALS_MS);
  const { instructor, line, studentId } = await openedGroup(
    browser,
    "Cedar",
    testInfo
  );
  await sends(browser, studentId, [
    { number: 1, text: NEARLY_AS_DONE },
    { number: 2, text: AS_DONE, defocusSeconds: A_LONG_DEFOCUS_S },
  ]);

  const called = line
    .getByRole("list", { name: "Call list" })
    .getByRole("listitem", { name: "Grace Hopper" });
  await expect(called).toContainText(
    "AI proposes “I have done it” after a long Defocus.",
    PROPOSALS_ARRIVE_WITHIN
  );
  await expect(called).toContainText("Question 2, C1.a");
  await expect(called.getByTestId("call-to-ask")).toHaveText(/^To ask: .+/);
  await goesToTheDeskAndBack(line, called);

  await called.getByRole("button", { name: "Detail" }).click();
  const detail = instructor.getByRole("region", {
    name: "Grace Hopper's detail",
  });
  await expect(answerTo(detail, 2)).toBeInViewport();
  await saveADeskNote(answerTo(detail, 2), "Opened the README at its line.");
  await expect(called).toContainText(
    "AI proposes “I can redo” and is not sure of it."
  );
  await expect(called).toContainText("Question 1, C1.b");

  await answerTo(detail, 1).getByText("Add a desk note").click();
  await saveADeskNote(answerTo(detail, 1), "Redid the calculation aloud.");
  await expect(line.getByTestId("nobody-to-call")).toHaveText(NOBODY);
});

async function anEmptyListSaysHowManyAnswersWait(
  instructor: Page,
  line: Locator
) {
  const dashboards = "**/api/instructor/groups/*/dashboard";
  await instructor.route(dashboards, async (route) => {
    const response = await route.fetch();
    const dashboard = await response.json();
    dashboard.proposals.answers_waiting = 2;
    await route.fulfill({ response, json: dashboard });
  });
  await instructor.reload();
  await expect(line.getByTestId("nobody-to-call")).toHaveText(
    "Nobody to call yet: 2 answers still waiting for a proposal."
  );
  await instructor.unroute(dashboards);
}

async function expectTheProposalOn(
  answer: Locator,
  side: string,
  criterion: string
) {
  const sides = answer.getByTestId("detail-criterion-sides");
  await expect(sides.locator('[data-side="meets"]')).toContainText(
    `Criterion: “${criterion}”`
  );
  await expect(sides.getByTestId("detail-proposal")).toHaveCount(1);
  await expect(
    sides.locator(`[data-side="${side}"]`).getByTestId("detail-proposal")
  ).toContainText("AI's proposal");
}

async function expectTheRestOnDemand(answer: Locator) {
  const onDemand = [
    "detail-question",
    "detail-other-levels",
    "detail-defocus",
    "detail-follow-up",
  ];
  for (const part of onDemand)
    await expect(answer.getByTestId(part)).toBeHidden();
  await answer.getByText("The whole question, the other levels").click();
  for (const part of onDemand)
    await expect(answer.getByTestId(part)).toBeVisible();
  const others = answer.getByTestId("detail-other-levels").locator("dt");
  await expect(others).toHaveText(["I can redo", "I understand", "Not yet"]);
}

test("every Student waits behind a closed disclosure, and their detail sets each answer's proposal on its side of one criterion", async ({
  browser,
}, testInfo) => {
  test.setTimeout(WITH_ITS_PROPOSALS_MS);
  const { instructor, line, studentId } = await openedGroup(
    browser,
    "Willow",
    testInfo
  );
  await anEmptyListSaysHowManyAnswersWait(instructor, line);
  await sends(browser, studentId, [
    { number: 1, text: AS_DONE },
    {
      number: 2,
      text: NEARLY_AS_DONE,
      link: PROOF,
      defocusSeconds: A_LONG_DEFOCUS_S,
    },
    { number: 2, text: AS_DONE, follow_up: true },
    { number: 3, text: OFF_THE_POINT },
  ]);

  const row = line.getByRole("row", { name: "Ada Lovelace" });
  await expect(row).toBeHidden();
  await line.getByText("Every Student", { exact: true }).click();
  await expect(row.getByTestId("dashboard-point")).toHaveText(
    [/^1 C1\.b: I have done it/, /^2 C1\.a: I have done it/, /^3 C1\.c: Not/],
    PROPOSALS_ARRIVE_WITHIN
  );
  await row.getByRole("button", { name: "Detail" }).click();

  const detail = instructor.getByRole("region", {
    name: "Ada Lovelace's detail",
  });
  await expectTheProposalOn(answerTo(detail, 1), "goes-beyond", "I can redo");
  await expectTheProposalOn(answerTo(detail, 2), "meets", "I have done it");
  await expectTheProposalOn(answerTo(detail, 3), "falls-short", "I understand");
  await expect(
    answerTo(detail, 2).getByTestId("detail-answer-text")
  ).toHaveText([new RegExp(NEARLY_AS_DONE), new RegExp(AS_DONE)]);
  await expectTheRestOnDemand(answerTo(detail, 2));
});
