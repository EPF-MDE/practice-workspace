import { expect, test } from "@playwright/test";
import { openStepWith } from "./helpers/material";

const FILE = "https://github.com/me/bakery/blob/main/orders.py";

test("a link that leaves the workspace opens a new tab, from a Step's text, a code block's source or the Instructor's answer", async ({
  page,
  context,
}) => {
  await context.route("https://github.com/**", (route) =>
    route.fulfill({ contentType: "text/html", body: "The source" })
  );
  const section = await openStepWith(
    page,
    `<p>Read <a href="${FILE}?in=text">the text's source</a> first.</p>
     <p><a href="${FILE}?in=code">the code's source</a></p>
     <pre><code class="language-python">import a\n</code></pre>`,
    [
      {
        type: "answer",
        locked: false,
        html: `<p>See <a href="${FILE}?in=answer">the answer's source</a>.</p>`,
      },
    ]
  );
  const workspace = page.url();

  for (const place of ["text", "code", "answer"]) {
    const opened = context.waitForEvent("page", { timeout: 5_000 });
    await section.getByRole("link", { name: `the ${place}'s source` }).click();
    const tab = await opened;
    await expect(tab).toHaveURL(`${FILE}?in=${place}`);
    expect(await tab.evaluate(() => window.opener)).toBeNull();
    await tab.close();
    expect(page.url()).toBe(workspace);
  }
});

test("a link inside the workspace stays in its tab", async ({
  page,
  context,
}) => {
  const section = await openStepWith(
    page,
    `<p><a href="#material">this Step</a>, <a href="/competencies/C2">C2</a></p>`
  );

  await section.getByRole("link", { name: "this Step" }).click();
  await expect(page).toHaveURL(/\/competencies\/C1#material$/);
  await section.getByRole("link", { name: "C2" }).click();
  await expect(page).toHaveURL(/\/competencies\/C2$/);
  expect(context.pages()).toHaveLength(1);
});
