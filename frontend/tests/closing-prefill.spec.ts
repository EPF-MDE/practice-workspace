import type { Page } from "@playwright/test";
import { expect, test } from "./helpers/test";
import type { CompetencyPage, EvidencePanel, PanelFact } from "../src/client";
import { closing } from "./helpers/closing";
import { signIn } from "./helpers/path";
import { rewriteResponse } from "./helpers/rewrite";
import { studentForThisRun } from "./helpers/student-per-run";

const PANEL = "**/api/competencies/C2/evidence-panel";
const RULESET = "https://github.com/me/lendly/settings/rules";
const FALLBACK = "https://github.com/me/lendly/tree/course-fallback";

const fact = (point: string, link: string | null): PanelFact => ({
  point,
  text: `A fact on ${point}.`,
  credited_to: "student",
  link,
  received_from: null,
});

function readsC2(panel: EvidencePanel, link: string | null = RULESET) {
  Object.assign(panel, {
    unavailable: null,
    empty: false,
    empty_text: null,
    changed_files: [],
    found: [
      {
        point: "C2.c",
        statement: null,
        facts: [fact("C2.c", null), fact("C2.c", link)],
        not_seen: null,
      },
    ],
    nothing_found: [
      { point: "C2.a", statement: null, to_get_there: null, not_seen: null },
    ],
    received: [
      {
        point: "C2.b",
        statement: null,
        text: "received from the course",
        facts: [fact("C2.b", FALLBACK)],
        not_seen: null,
      },
    ],
    not_visible: [],
  });
}

const reads = (page: Page, link?: string | null) =>
  rewriteResponse<EvidencePanel>(page, PANEL, (panel) => readsC2(panel, link));

function sentLevels(page: Page) {
  const sent: unknown[] = [];
  page.on("request", (request) => {
    if (
      request.method() === "POST" &&
      request.url().endsWith("/C2/self-assessment")
    )
      sent.push(request.postDataJSON().levels);
  });
  return sent;
}

test("a point the Repository reading found comes set to the top level with its first link, and nothing is sent before the Student presses send", async ({
  page,
}, testInfo) => {
  await reads(page);
  const sent = sentLevels(page);
  await signIn(page, studentForThisRun(1011, testInfo));
  await page.goto("/competencies/C2");
  const close = closing(page);

  await expect(close.level("C2.c", "I have done it")).toBeChecked();
  await expect(
    close.section.getByTestId("point-C2.c").getByRole("textbox")
  ).toHaveValue(RULESET);
  await expect(close.section.getByTestId("received-C2.b")).toBeVisible();
  for (const point of ["C2.a", "C2.b"])
    await expect(
      close.section.getByTestId(`point-${point}`).getByRole("radio", {
        checked: true,
      })
    ).toHaveCount(0);
  expect(sent).toEqual([]);

  await close.sendSelfAssessment.click();
  await expect(close.section.getByTestId("sa-sent")).toContainText("Version 1");
  expect(sent).toEqual([{ "C2.c": { level: "done", link: RULESET } }]);
});

test("a level the Student chose, kept in the browser or sent, is never overwritten by the Repository reading", async ({
  page,
}, testInfo) => {
  await reads(page);
  await signIn(page, studentForThisRun(1012, testInfo));
  await page.goto("/competencies/C2");
  const close = closing(page);
  await expect(close.level("C2.c", "I have done it")).toBeChecked();

  await close.rate("C2.c", "I can redo");
  await page.reload();
  await expect(close.level("C2.c", "I can redo")).toBeChecked();
  await expect(close.section.getByTestId("found-C2.c")).toBeVisible();
  await expect(close.level("C2.c", "I can redo")).toBeChecked();

  await close.sendSelfAssessment.click();
  await expect(close.section.getByTestId("sa-sent")).toContainText("Version 1");
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  await expect(close.section.getByTestId("found-C2.c")).toBeVisible();
  await expect(close.level("C2.c", "I can redo")).toBeChecked();
});

test("a draft level, at any level, stays when the Repository reading found the point", async ({
  page,
}) => {
  await reads(page);
  await signIn(page, 1052);
  await page.evaluate(
    (key) =>
      localStorage.setItem(
        key,
        JSON.stringify({ "C2.c": { level: "not-yet", link: "" } })
      ),
    "practice-workspace:1052:C2:levels"
  );
  await page.goto("/competencies/C2");
  const close = closing(page);

  await expect(close.section.getByTestId("found-C2.c")).toBeVisible();
  await expect(close.level("C2.c", "Not yet")).toBeChecked();
});

test("when the reading arrives after the form, the found point is still pre-filled; a found point without a link is not", async ({
  page,
}) => {
  await reads(page);
  let release = () => {};
  const released = new Promise<void>((done) => {
    release = done;
  });
  await page.route(PANEL, async (route) => {
    await released;
    await route.fallback();
  });
  await signIn(page, 1022);
  await page.goto("/competencies/C2");
  const close = closing(page);

  await expect(close.section).toContainText("Reading your Evidence Project…");
  await close.rate("C2.a", "I understand");
  await expect(close.level("C2.c", "I have done it")).not.toBeChecked();
  release();
  await expect(close.level("C2.c", "I have done it")).toBeChecked();
  await expect(close.level("C2.a", "I understand")).toBeChecked();

  await page.unrouteAll();
  await reads(page, null);
  await page.reload();
  await expect(close.section.getByTestId("found-C2.c")).toBeVisible();
  await expect(close.level("C2.c", "I have done it")).not.toBeChecked();
  await expect(close.level("C2.a", "I understand")).toBeChecked();
});

test("when the panel fails, the Self-assessment still works and the reading says so once", async ({
  page,
}) => {
  await page.route(PANEL, (route) => route.fulfill({ status: 500 }));
  await signIn(page, 1051);
  await page.goto("/competencies/C2");
  const close = closing(page);

  await close.rate("C2.a", "I can redo");
  await expect(close.level("C2.a", "I can redo")).toBeChecked();
  await expect(
    close.section.getByText("panel cannot be shown just now")
  ).toHaveCount(1);
  await expect(close.section.locator('[data-testid^="reading-"]')).toHaveCount(
    0
  );

  await page.setViewportSize({ width: 1280, height: 900 });
  const rows = await close.section
    .getByRole("list", {
      name: "Your Self-assessment and the Repository reading, point by point",
    })
    .boundingBox();
  const alone = await close.section.getByTestId("point-C2.a").boundingBox();
  expect(alone?.width).toBe(rows?.width);
});

test("after the Close a never-rated point is pre-filled; after the Reading Day none is", async ({
  page,
}) => {
  await reads(page);
  let over = false;
  await rewriteResponse<CompetencyPage>(
    page,
    "**/api/competencies/C2",
    (competency) => {
      competency.closed = true;
      competency.reading_day_passed = over;
    }
  );
  await signIn(page, 1052);
  await page.goto("/competencies/C2");
  const close = closing(page);
  await expect(close.section).toContainText("The workspace has closed.");
  await expect(close.level("C2.c", "I have done it")).toBeChecked();

  over = true;
  await page.reload();
  await expect(close.section).toContainText("The Reading Day has passed");
  await expect(close.section.getByTestId("found-C2.c")).toBeVisible();
  await expect(close.level("C2.c", "I have done it")).not.toBeChecked();
});
