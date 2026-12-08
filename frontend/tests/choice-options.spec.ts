import { expect, test } from "@playwright/test";
import { openStepWith } from "./helpers/material";

const IMPORT = "`import a`, then `import b`";

test("a choice field shows one option per row, its code as code, and sends the option as the Course wrote it", async ({
  page,
}) => {
  const section = await openStepWith(page, "<p>Choose.</p>", [
    {
      type: "field",
      id: "which",
      kind: "choice",
      label_html: "<p>Which one?</p>",
      options: ["No", IMPORT],
    },
  ]);
  const plain = section.getByRole("radio", { name: "No", exact: true });
  const code = section.getByRole("radio", { name: "import a, then import b" });
  await expect(section.locator("label code")).toHaveText([
    "import a",
    "import b",
  ]);
  expect((await code.boundingBox())?.y).toBeGreaterThan(
    (await plain.boundingBox())?.y ?? Number.NaN
  );

  await code.check();
  const sending = page.waitForRequest("**/answer");
  await section.getByRole("button", { name: "Send my answer" }).click();

  expect((await sending).postDataJSON()).toEqual({ fields: { which: IMPORT } });
});
