import type { Locator, Page } from "@playwright/test";
import { expect, test } from "./helpers/test";
import { closing } from "./helpers/closing";
import { signIn } from "./helpers/path";
import { studentForThisRun } from "./helpers/student-per-run";

const READS_A_BRANCH = 1041;
const READS_EMPTY = 1042;
const DECLARES_A_PROJECT = 1043;
const GRACE = 1002;

const notReadable = (repository: string) => `${repository}-private`;
const onGitHub = (repository: string) => `https://github.com/${repository}`;

const closingPanel = (page: Page) =>
  closing(page).section.getByTestId("evidence-panel");

test("the Evidence panel says what the Reading Day would find, then the closing step declares an Evidence Project for its Competency alone", async ({
  page,
}, testInfo) => {
  await signIn(page, studentForThisRun(DECLARES_A_PROJECT, testInfo));
  await page.goto("/competencies/C1");
  await readThePanel(page);

  const close = closing(page);
  await checkAccess(close.evidence);
  await readTheFormInOrder(close);

  await close.rate("C1.a", "I understand");
  await close.sendSelfAssessment.click();
  await expect(close.section.getByTestId("sa-sent")).toContainText("Version 1");
  await close.example.fill("The orders timeout on my bakery.");
  await close.confirm.click();
  await expect(close.section.getByTestId("plan-sent")).toContainText(
    "Version 1 confirmed"
  );
  await expect(close.evidence.getByTestId("declared")).toContainText(
    "https://github.com/joan/bakery"
  );

  const panel = closingPanel(page);
  await expect(panel.getByTestId("evidence-panel-project")).toHaveText(
    "joan/bakery"
  );
  await expect(panel.getByTestId("changed-files")).toHaveCount(0);
  await page.goto("/competencies/C2");
  await expect(
    closingPanel(page).getByTestId("evidence-panel-project")
  ).toHaveText("joan-willow/lendly");
  await expect(
    closing(page).evidence.getByTestId("roster-evidence-project")
  ).toContainText("Nothing else declared for C2");

  await page.goto("/competencies/C1");
  await closing(page)
    .evidence.getByRole("button", { name: /Withdraw it/ })
    .click();
  await expect(
    closing(page).evidence.getByTestId("roster-evidence-project")
  ).toBeVisible();
  await expect(
    closingPanel(page).getByTestId("evidence-panel-project")
  ).toHaveText("joan-willow/lendly");
  await expect(closingPanel(page).getByTestId("changed-files")).toContainText(
    "feature/order-timeout"
  );
});

async function readThePanel(page: Page) {
  const panel = closingPanel(page);
  await expect(panel.getByTestId("changed-files")).toContainText(
    "feature/order-timeout changes 3 files"
  );
  await expect(panel.getByTestId("evidence-panel-not-judged")).toContainText(
    "does not judge them"
  );

  const checked = await panel
    .getByTestId("evidence-panel-last-checked-at")
    .textContent();
  await panel.getByRole("button", { name: "Refresh" }).click();
  await expect(
    panel.getByTestId("evidence-panel-last-checked-at")
  ).not.toHaveText(checked ?? "");

  await panel
    .getByRole("button", { name: "My work doesn't show here" })
    .click();
  await expect(
    page.getByRole("textbox", { name: "Your question on Close C1" })
  ).toBeFocused();
}

test("at the closing step, each point's Self-assessment faces its Repository reading on one row, in the Course's order", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await signIn(page, READS_A_BRANCH);
  await page.goto("/competencies/C2");
  const section = closing(page).section;
  const rows = section.getByRole("list", {
    name: "Your Self-assessment and the Repository reading, point by point",
  });

  await expect(rows.locator(":scope > li")).toHaveText([
    /^C2\.a/,
    /^C2\.b/,
    /^C2\.c/,
  ]);
  await expect(section.getByTestId("found-C2.c")).toBeVisible();
  for (const point of ["C2.a", "C2.b", "C2.c"]) {
    const mine = await box(section.getByTestId(`point-${point}`));
    const reading = await box(section.getByTestId(`reading-${point}`));
    expect(reading.y).toBe(mine.y);
    expect(reading.x).toBeGreaterThanOrEqual(mine.x + mine.width);
  }
  await expect(
    rows.getByText("I can let a release reach production only on a signal.")
  ).toHaveCount(1);

  const found = section.getByTestId("reading-C2.c");
  await expect(found).toHaveAttribute("data-status", "found");
  await expect(found.getByTestId("found-C2.c")).toContainText(
    "Found: The ruleset on main requires"
  );
  await expect(found.getByTestId("not-seen")).toBeVisible();

  const twoFacts = closingPanel(page).getByTestId("found-C2.d");
  await expect(twoFacts).toHaveCount(1);
  await expect(twoFacts.getByText("Found:")).toHaveCount(2);

  const notFound = section.getByTestId("reading-C2.b");
  await expect(notFound).toHaveAttribute("data-status", "nothing_found");
  await expect(notFound.getByTestId("nothing-found-C2.b")).toContainText(
    "Nothing found yet."
  );

  await page.goto("/competencies/C3");
  const notVisible = closing(page).section.getByTestId("reading-C3.a");
  await expect(notVisible).toHaveAttribute("data-status", "not_visible");
  await expect(notVisible.getByTestId("not-visible-C3.a")).toContainText(
    "show it at the Eval"
  );
  await expect(notVisible.getByTestId("not-visible-C3.a")).toContainText(
    "A screenshot of my project's error tracking"
  );
});

test("under 900 px wide, each point's Repository reading comes right under its Self-assessment", async ({
  page,
}) => {
  await page.setViewportSize({ width: 600, height: 900 });
  await signIn(page, READS_A_BRANCH);
  await page.goto("/competencies/C2");
  const section = closing(page).section;
  await expect(section.getByTestId("found-C2.c")).toBeVisible();

  for (const [point, next] of [
    ["C2.a", "C2.b"],
    ["C2.b", "C2.c"],
  ]) {
    const mine = await box(section.getByTestId(`point-${point}`));
    const reading = await box(section.getByTestId(`reading-${point}`));
    const nextMine = await box(section.getByTestId(`point-${next}`));
    expect(reading.y).toBeGreaterThanOrEqual(mine.y + mine.height);
    expect(reading.y + reading.height).toBeLessThanOrEqual(nextMine.y);
  }
});

const WIDE = { width: 1400, height: 900 };
const STEP_TEXT = 544;
const COLUMN_GAP = 40;

test("on a wide screen, every section of a Path has the one width of the Steps before the closing step", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  await signIn(page, READS_A_BRANCH);
  for (const competency of ["C1", "C2"]) {
    await page.goto(`/competencies/${competency}`);
    await expect(closingPanel(page)).toBeVisible();
    const parts = page.locator("main > header, main > section");
    const boxes = await parts.evaluateAll((all) =>
      all.map((part) => {
        const { x, width } = part.getBoundingClientRect();
        return { x, width };
      })
    );
    expect(boxes.length).toBeGreaterThan(2);
    for (const each of boxes) expect(each).toEqual(boxes[0]);
  }
});

test("on a wide screen, the Evidence Plan has nothing to look up and takes the closing step's whole width", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  await signIn(page, READS_A_BRANCH);
  await page.goto("/competencies/C2");
  const { section, plan } = closing(page);
  const whole = await box(section);
  const planBox = await box(plan);

  expect(planBox.x).toBe(whole.x);
  expect(planBox.width).toBe(whole.width);
});

test("at the closing step, the Student rates on the left and looks the Reading up on the right, at the Steps' column split", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  await signIn(page, READS_A_BRANCH);
  await page.goto("/competencies/C2");
  const section = closing(page).section;
  const reading = await box(section.getByTestId("reading-C2.a"));
  const mine = await box(section.getByTestId("point-C2.a"));
  const overview = await box(closingPanel(page));
  const heading = await box(
    section.getByRole("heading", { name: "Your Self-assessment" })
  );

  expect(mine.width).toBe(STEP_TEXT);
  expect(reading.x).toBe(mine.x + STEP_TEXT + COLUMN_GAP);
  expect(overview.x).toBe(reading.x);
  expect(overview.width).toBe(reading.width);
  expect(heading.y).toBeGreaterThan(overview.y + overview.height);

  const help = await box(section.getByTestId("declare-help"));
  const field = await box(
    section.getByTestId("evidence-project").getByRole("textbox").first()
  );
  expect(help.x).toBe(reading.x);
  expect(field.x + field.width).toBeLessThanOrEqual(mine.x + STEP_TEXT);
});

const NARROW = { width: 600, height: 900 };
const NO_GAP = 40;

test("on a wide screen, the closing step's intro reads on the left like a Step's text, with the Reading card beside it, and the Self-assessment follows with no gap", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  await signIn(page, READS_A_BRANCH);
  await page.goto("/competencies/C2");
  const section = closing(page).section;
  const intro = await box(section.getByTestId("closing-intro"));
  const card = await box(closingPanel(page));
  const heading = await box(
    section.getByRole("heading", { name: "Your Self-assessment" })
  );
  const first = await box(section.getByTestId("point-C2.a"));

  expect(intro.width).toBe(STEP_TEXT);
  expect(card.x).toBe(intro.x + STEP_TEXT + COLUMN_GAP);
  expect(card.y).toBe(intro.y);
  expect(heading.y).toBeGreaterThan(
    Math.max(intro.y + intro.height, card.y + card.height)
  );
  expect(first.y - (heading.y + heading.height)).toBeLessThan(NO_GAP);
});

test("on a narrow screen, the closing step's intro comes first, then the Reading card, then the Self-assessment", async ({
  page,
}) => {
  await page.setViewportSize(NARROW);
  await signIn(page, READS_A_BRANCH);
  await page.goto("/competencies/C2");
  const section = closing(page).section;
  const intro = await box(section.getByTestId("closing-intro"));
  const card = await box(closingPanel(page));
  const heading = await box(
    section.getByRole("heading", { name: "Your Self-assessment" })
  );

  expect(card.x).toBe(intro.x);
  expect(card.y).toBeGreaterThan(intro.y + intro.height);
  expect(heading.y).toBeGreaterThan(card.y + card.height);
});

async function box(locator: Locator) {
  await expect(locator).toBeVisible();
  const found = await locator.boundingBox();
  if (!found) throw new Error("no box");
  return found;
}

test("the closing step says once, above the point rows, how much of the Evidence Project the reading covered", async ({
  page,
}) => {
  await signIn(page, READS_A_BRANCH);
  await page.goto("/competencies/C2");
  const panel = closingPanel(page);
  const rows = closing(page).section.getByRole("list", {
    name: "Your Self-assessment and the Repository reading, point by point",
  });

  const lookedFor = panel.getByTestId("evidence-panel-looked-for");
  await expect(lookedFor).toHaveCount(1);
  await expect(lookedFor).toHaveText(
    /\(\d+ branch(es)?, \d+ pull requests? read\)/
  );
  expect((await lookedFor.boundingBox())?.y ?? Infinity).toBeLessThan(
    (await rows.boundingBox())?.y ?? -Infinity
  );
});

test("beyond the step's points, only found and received work shows: a point the Course does not have gets no nothing-found nor not-visible line", async ({
  page,
}) => {
  await signIn(page, READS_A_BRANCH);
  await page.goto("/competencies/C2");
  const panel = closingPanel(page);
  const rows = closing(page).section.getByRole("list", {
    name: "Your Self-assessment and the Repository reading, point by point",
  });
  const missing =
    '[data-testid^="nothing-found-"], [data-testid^="not-visible-"]';

  await expect(panel.getByTestId("found-C2.d")).toBeVisible();
  await expect(rows.locator(missing)).not.toHaveCount(0);
  expect(await closing(page).section.locator(missing).count()).toBe(
    await rows.locator(missing).count()
  );
});

test("on C1, which shows the changed files, they show once above the points, tied to none, and every point says to show it at the Eval with its proof", async ({
  page,
}) => {
  await signIn(page, READS_A_BRANCH);
  await page.goto("/competencies/C1");
  const panel = closingPanel(page);

  await expect(panel.getByTestId("changed-files")).toHaveCount(1);
  await expect(panel.getByTestId("evidence-panel-not-judged")).toBeVisible();
  for (const point of ["C1.a", "C1.b", "C1.c", "C1.d"])
    await expect(
      closing(page).section.getByTestId(`not-visible-${point}`)
    ).toContainText("show it at the Eval");
});

async function readTheFormInOrder(close: ReturnType<typeof closing>) {
  const { evidence } = close;
  let before = evidence.getByRole("heading", {
    name: "Your Evidence Project",
  });
  for (const after of [
    close.url,
    close.whatToRead,
    evidence.getByRole("button", { name: "Check access" }),
    close.example,
    close.confirm,
    evidence.getByRole("heading", { name: "Instructor's Evidence Reading" }),
  ]) {
    const next = await after.elementHandle();
    expect(
      await before.evaluate(
        (one, other) =>
          Boolean(
            one.compareDocumentPosition(other as Node) &
              Node.DOCUMENT_POSITION_FOLLOWING
          ),
        next
      )
    ).toBe(true);
    before = after;
  }
}

async function checkAccess(evidence: Locator) {
  await expect(
    evidence.getByRole("heading", { name: "Your Evidence Project" })
  ).toBeVisible();
  const reading = evidence.getByTestId("declare-help");
  await expect(
    reading.getByRole("heading", { name: "Instructor's Evidence Reading" })
  ).toBeVisible();
  await expect(reading.getByRole("paragraph").first()).toHaveText(
    "From the Reading Day, the Instructor reads the project you declare with an AI tool: what this Evidence Reading finds feeds your Eval and your Feedback Letter. If you cannot agree to that, keep your Evidence Project instead."
  );
  await expect(reading).toContainText("“C1, C2, C3 in the making”");
  await expect(evidence.getByTestId("declare-help")).toContainText(
    "behind a login"
  );

  const url = evidence.getByRole("textbox", { name: /its https address/ });
  await url.fill(onGitHub(notReadable("joan/bakery")));
  await evidence.getByRole("button", { name: "Check access" }).click();
  await expect(evidence.getByTestId("access")).toContainText(
    "Not readable yet: grant read-only access."
  );
  await url.fill("https://github.com/joan/bakery");
  await evidence
    .getByRole("textbox", { name: /A note saying what to read/ })
    .fill("The README, then the orders pull request.");
  await evidence.getByRole("button", { name: "Check access" }).click();
  await expect(evidence.getByTestId("access")).toContainText("Readable");
}

test("an empty repository reads as a provisional reading; a GitLab project and a repository the App cannot read are said as such", async ({
  page,
}, testInfo) => {
  await signIn(page, studentForThisRun(READS_EMPTY, testInfo));
  await page.goto("/competencies/C1");

  await expect(
    closingPanel(page).getByTestId("evidence-panel-empty")
  ).toContainText(
    "On your Evidence Project, no branch or pull request changes a file beyond the course's code (1 branch, 0 pull requests read)."
  );
  await expect(
    closingPanel(page).getByTestId("evidence-panel-empty")
  ).toContainText("a provisional reading, not a zero");

  const close = closing(page);
  await expect(
    await close.declare("https://gitlab.com/hedy/radio", "The README first.")
  ).toHaveAttribute("data-status", "gitlab");
  await close.rate("C1.a", "I understand");
  await close.sendSelfAssessment.click();
  await expect(close.section.getByTestId("sa-sent")).toContainText("Version 1");
  await close.example.fill("The radio's README.");
  await close.confirm.click();
  await expectNotRead(closingPanel(page), "hedy/radio");

  await close.declare(onGitHub(notReadable("hedy/radio")), "The README first.");
  await close.evidence
    .getByRole("button", { name: "Change my Evidence Project" })
    .click();
  await expect(
    close.evidence.getByTestId("declared").getByTestId("access")
  ).toHaveAttribute("data-status", "not-readable");
  await expect(
    close.evidence.getByTestId("declared").getByRole("link")
  ).toHaveAttribute("target", "_blank");
  await expectNotRead(closingPanel(page), notReadable("hedy/radio"));
  await page.goto("/competencies/C3");
  await expect(
    closingPanel(page).getByTestId("evidence-panel-project")
  ).toHaveText("hedy-cedar/skywatch");
});

test("a draft of an Evidence Project kept before its note was named what to read still fills the closing step", async ({
  page,
}) => {
  await signIn(page, GRACE);
  await page.evaluate(({ key, draft }) => localStorage.setItem(key, draft), {
    key: `practice-workspace:${GRACE}:C2:evidence`,
    draft: JSON.stringify({
      url: "https://github.com/grace/compiler",
      note: "The README first.",
    }),
  });
  await page.goto("/competencies/C2");

  const close = closing(page);
  await expect(close.url).toHaveValue("https://github.com/grace/compiler");
  await expect(close.whatToRead).toHaveValue("The README first.");
});

async function expectNotRead(panel: Locator, repository: string) {
  await expect(panel.getByTestId("evidence-panel-project")).toHaveText(
    repository
  );
  await expect(panel.getByTestId("evidence-panel-unavailable")).toBeVisible();
  await expect(panel.getByTestId("evidence-panel-empty")).toHaveCount(0);
}

test("a point the Student only received from a Fallback Branch shows as received from the course, not as found", async ({
  page,
}) => {
  await signIn(page, READS_A_BRANCH);
  await page.goto("/competencies/C2");
  const panel = closing(page).section;

  await expect(panel.getByTestId("received-C2.a")).toContainText(
    "received from the course"
  );
  await expect(panel.getByTestId("received-C2.a")).toContainText(
    "demo-2030-fallback-first-gate"
  );
  await expect(panel.getByTestId("received-C2.c")).toHaveCount(0);
  await expect(
    panel.getByTestId("received-C2.a").getByTestId("fact-C2.a")
  ).toBeVisible();
  await expect(panel.getByTestId("found-C2.a")).toHaveCount(0);
});
