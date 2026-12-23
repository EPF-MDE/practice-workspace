import type { Browser, Page } from "@playwright/test";
import { INSTRUCTOR_GITHUB_ID } from "../instance";
import { type GroupName, groupForThisRun } from "./helpers/group-per-run";
import { runOf } from "./helpers/student-per-run";
import { expect, test } from "./helpers/test";

const IN_TURN: GroupName[] = ["Willow", "Cedar"];

async function signedIn(browser: Browser, githubId: string | number) {
  const page: Page = await (await browser.newContext()).newPage();
  await page.goto(`/auth/login?github_id=${githubId}`);
  return page;
}

test("the Instructor opens a Group, and its Student's page follows without a reload", async ({
  browser,
}, testInfo) => {
  const basedOn = IN_TURN[runOf(testInfo) % IN_TURN.length] ?? "Willow";
  const group = groupForThisRun(basedOn, testInfo);
  const studentPage = await signedIn(browser, group.studentId);
  await studentPage.goto("/eval");
  const session = studentPage.getByTestId("eval-session");
  await expect(session).toContainText("The Eval is on 20 April 2099");

  const instructor = await signedIn(browser, INSTRUCTOR_GITHUB_ID);
  await expect(instructor).toHaveURL(/\/instructor$/);
  const line = instructor.getByRole("listitem", {
    name: `Group ${group.name}`,
    exact: true,
  });
  await expect(line.getByTestId("group-session-state")).toHaveText("Not open");
  await line.getByRole("button", { name: "Open" }).click();

  await expect(line.getByTestId("group-session-state")).toHaveText("Open");
  await expect(session).toHaveAttribute("data-state", "open");
  await expect(line.getByTestId("without-evidence-record")).toBeVisible();
  await expect(line.getByTestId("dashboard-status-line")).toHaveText(
    "Claude Code: no batch asked for since the Instance started, 0 answers waiting"
  );

  await line.getByRole("button", { name: "Pause" }).click();
  await expect(session).toHaveAttribute("data-state", "paused");
  await line.getByRole("button", { name: "Resume" }).click();
  await expect(session).toHaveAttribute("data-state", "open");
  await line.getByRole("button", { name: "Close" }).click();
  await expect(session).toHaveAttribute("data-state", "closed");
});

test("the Instructor allows a Student a Solo session, and their page says when it starts", async ({
  browser,
}, testInfo) => {
  const notTheOneOpened = IN_TURN[(runOf(testInfo) + 1) % IN_TURN.length];
  const group = groupForThisRun(notTheOneOpened ?? "Cedar", testInfo);
  const studentPage = await signedIn(browser, group.studentId);
  await studentPage.goto("/eval");
  await expect(studentPage.getByTestId("eval-session")).toBeVisible();
  await expect(studentPage.getByTestId("eval-solo-session")).toHaveCount(0);

  const instructor = await signedIn(browser, INSTRUCTOR_GITHUB_ID);
  const line = instructor.getByRole("listitem", {
    name: `Group ${group.name}`,
    exact: true,
  });
  const solo = line.getByTestId("solo-sessions");
  await solo.getByText("Solo sessions (0 allowed)").click();
  await solo.getByRole("button", { name: "Allow a Solo session" }).click();

  await expect(solo.getByText("Solo sessions (1 allowed)")).toBeVisible();
  await expect(solo.getByText("Allowed, not started")).toBeVisible();
  await expect(studentPage.getByTestId("eval-solo-session")).toContainText(
    "you can start it on 20 April 2099"
  );
});

test("a Student cannot open the Group sessions", async ({ browser }) => {
  const page = await signedIn(browser, 1011);

  await page.goto("/instructor");

  await expect(
    page.getByText("Only the Instructor opens the Group sessions.")
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Open" })).toHaveCount(0);
});

test("the Instructor lands on the Group sessions from the home page, and signs out", async ({
  browser,
}) => {
  const instructor = await signedIn(browser, INSTRUCTOR_GITHUB_ID);

  for (const page of ["/", "/eval", "/sign-in"]) {
    await instructor.goto(page);
    await expect(instructor).toHaveURL(/\/instructor$/);
  }
  await instructor.getByRole("button", { name: "Sign out" }).click();

  await expect(instructor).toHaveURL(/\/sign-in$/);
  await expect(
    instructor.getByRole("link", { name: "Sign in with GitHub" })
  ).toBeVisible();
});
