import type { Browser, Page, TestInfo } from "@playwright/test";
import { INSTRUCTOR_GITHUB_ID } from "../instance";
import { expect, test } from "./helpers/test";

const A_STUDENT_PER_GROUP = [
  { id: 1001, group: "Willow", opensAt: "20 April 2099 at 09:00" },
  { id: 1002, group: "Cedar", opensAt: "20 April 2099 at 14:00" },
];

function groupForThisRun(testInfo: TestInfo) {
  const run =
    testInfo.repeatEachIndex * (testInfo.project.retries + 1) + testInfo.retry;
  const chosen = A_STUDENT_PER_GROUP[run];
  if (!chosen)
    throw new Error(
      `Run ${run} has no Group left to open: the Instance holds each Group's session for as long as it runs`
    );
  return chosen;
}

async function signedIn(browser: Browser, githubId: string | number) {
  const page: Page = await (await browser.newContext()).newPage();
  await page.goto(`/auth/login?github_id=${githubId}`);
  return page;
}

test("the Instructor opens a Group, and its Student's page follows without a reload", async ({
  browser,
}, testInfo) => {
  const student = groupForThisRun(testInfo);
  const studentPage = await signedIn(browser, student.id);
  await studentPage.goto("/eval");
  const session = studentPage.getByTestId("eval-session");
  await expect(session).toContainText(`opens on ${student.opensAt}`);

  const instructor = await signedIn(browser, INSTRUCTOR_GITHUB_ID);
  await expect(instructor).toHaveURL(/\/instructor$/);
  const line = instructor.getByRole("listitem", {
    name: `Group ${student.group}`,
  });
  await expect(line.getByTestId("group-session-state")).toHaveText("Not open");
  await line.getByRole("button", { name: "Open" }).click();

  await expect(line.getByTestId("group-session-state")).toHaveText("Open");
  await expect(session).toHaveAttribute("data-state", "open");
  await expect(line.getByTestId("without-evidence-record")).toBeVisible();

  await line.getByRole("button", { name: "Pause" }).click();
  await expect(session).toHaveAttribute("data-state", "paused");
  await line.getByRole("button", { name: "Resume" }).click();
  await expect(session).toHaveAttribute("data-state", "open");
  await line.getByRole("button", { name: "Close" }).click();
  await expect(session).toHaveAttribute("data-state", "closed");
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
