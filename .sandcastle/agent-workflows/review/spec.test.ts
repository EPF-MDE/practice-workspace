import { spawnSync } from "node:child_process";
import {
  chmodSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, it } from "vitest";
import { describeWhereBashRunsTheStep } from "../shared/bash-version";
import { stepScript } from "../shared/step-script";

const REPO = "EPF-MDE/practice-workspace";

type Comment = {
  id?: number;
  author: "OWNER" | "MEMBER" | "COLLABORATOR" | "CONTRIBUTOR" | "NONE";
  body: string;
};

type Issue = {
  title?: string;
  body: string;
  state?: "open" | "closed";
  comments?: Comment[];
};

type Answer = unknown | { error: string };

const asComment = ({ id = 1, author, body }: Comment) => ({
  id,
  user: { login: author.toLowerCase() },
  created_at: "2026-12-13T10:00:00Z",
  author_association: author,
  body,
});

const issueAnswers = (issues: Record<number, Issue>) =>
  Object.fromEntries(
    Object.entries(issues).flatMap(([n, { title, body, state, comments }]) => [
      [
        `issues/${n}`,
        {
          number: Number(n),
          title: title ?? `Title of ${n}`,
          state: state ?? "open",
          body,
        },
      ],
      [`issues/${n}/comments`, (comments ?? []).map(asComment)],
    ])
  );

const FAKE_GH = (dir: string) => `#!/bin/bash
echo "gh $*" >> "${dir}/calls"
case "$1" in
  pr) cat "${dir}/pr-body" ;;
  api)
    shift
    [ "$1" != --paginate ] || shift
    path="\${1%%\\?*}"
    case "$path" in
      user) echo reviewer ;;
      */collaborators) ;;
      */pulls/*/comments) echo '[]' ;;
      *)
        key=$(printf '%s' "\${path#repos/${REPO}/}" | tr / _)
        if [ -f "${dir}/api/$key.error" ]; then cat "${dir}/api/$key.error" >&2; exit 1; fi
        if [ -f "${dir}/api/$key" ]; then cat "${dir}/api/$key"; exit 0; fi
        echo 'gh: Not Found (HTTP 404)' >&2
        exit 1
        ;;
    esac
    ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`;

const collect = (prBody: string, answers: Record<string, Answer>) => {
  const dir = mkdtempSync(join(tmpdir(), "review-spec-"));
  mkdirSync(join(dir, "api"));
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(join(dir, "pr-body"), prBody);
  for (const [path, answer] of Object.entries(answers)) {
    const key = path.replaceAll("/", "_");
    if (answer !== null && typeof answer === "object" && "error" in answer) {
      writeFileSync(join(dir, "api", `${key}.error`), String(answer.error));
    } else {
      writeFileSync(join(dir, "api", key), JSON.stringify(answer));
    }
  }
  writeFileSync(join(dir, "gh"), FAKE_GH(dir));
  chmodSync(join(dir, "gh"), 0o755);
  const script = stepScript(
    "agent-review.yml",
    "review",
    "Collect the three primary sources"
  ).replaceAll("/tmp/", `${dir}/`);
  const result = spawnSync("bash", ["-e", "-c", script], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GH_REPO: REPO,
      PR_NUMBER: "300",
    },
  });
  const spec = existsSync(join(dir, "review-spec.md"))
    ? readFileSync(join(dir, "review-spec.md"), "utf8")
    : "";
  const parts = spec.split(/^(?=# )/m).filter((part) => part.startsWith("# "));
  const heading = (part: string) => part.split("\n", 1)[0];
  return {
    status: result.status,
    stderr: result.stderr,
    spec,
    calls: readFileSync(join(dir, "calls"), "utf8"),
    headings: parts.map(heading),
    part: (mark: string) =>
      parts.find((part) => heading(part).includes(mark)) ?? "",
    partWith: (text: string) => parts.find((part) => part.includes(text)) ?? "",
  };
};

const TICKET = 290;
const SPEC = 100;

const sibling = (number: number, state: "open" | "closed") => ({
  number,
  title: `Sibling ticket ${number}`,
  state,
});

const aTicketWithItsSpec = (
  ticket: Partial<Issue> = {},
  more: Record<string, Answer> = {}
) => ({
  ...issueAnswers({
    [TICKET]: {
      body: `The ticket's own text. Part of #${SPEC}.`,
      ...ticket,
    },
    [SPEC]: {
      body: "The spec's own text, which names #170.",
      comments: [
        { author: "OWNER", body: "A decision on the spec." },
        { author: "NONE", body: "A passer-by on the spec." },
      ],
    },
  }),
  [`issues/${TICKET}/parent`]: {
    number: SPEC,
    title: "The spec",
    state: "open",
    body: "The spec's own text, which names #170.",
  },
  [`issues/${SPEC}/sub_issues`]: [
    sibling(281, "closed"),
    sibling(TICKET, "open"),
    sibling(282, "open"),
  ],
  ...more,
});

describeWhereBashRunsTheStep("the review's spec: its four parts", () => {
  it("holds the ticket, its spec, what it links to and the spec's other tickets, each under its heading", () => {
    const { status, part, partWith, headings } = collect(
      `Closes #${TICKET}`,
      aTicketWithItsSpec(
        {
          body: `The ticket's own text. See #157 and ${REPO}#161.`,
          comments: [
            { author: "MEMBER", body: "Read the decision: #162." },
            { author: "OWNER", body: "Another word from the Instructor." },
          ],
        },
        issueAnswers({
          157: { body: "Issue 157's text.", comments: [] },
          161: { body: "Issue 161's text." },
          162: {
            body: "Issue 162's text.",
            comments: [{ author: "COLLABORATOR", body: "Settled on 162." }],
          },
        })
      )
    );

    expect(status).toBe(0);
    expect(headings[0]).toContain(`#${TICKET}`);
    expect(part(`#${TICKET}`)).toContain("The ticket's own text.");
    expect(part(`#${TICKET}`)).toContain("Read the decision: #162.");
    expect(part(`#${TICKET}`)).toContain("Another word from the Instructor.");
    expect(part(`#${SPEC}`)).toContain("The spec's own text");
    expect(part(`#${SPEC}`)).toContain("A decision on the spec.");
    expect(part("#157")).toContain("Issue 157's text.");
    expect(part("#161")).toContain("Issue 161's text.");
    expect(part("#162")).toContain("Settled on 162.");
    const built = partWith("Sibling ticket 281");
    expect(built).not.toBe(part(`#${SPEC}`));
    expect(built.split("\n", 1)[0]).toContain(`#${SPEC}`);
    expect(built).toMatch(/#281 \(closed\): Sibling ticket 281/);
    expect(built).toMatch(/#282 \(open\): Sibling ticket 282/);
    expect(built).not.toContain(`Sibling ticket ${TICKET}`);
  });
});

describeWhereBashRunsTheStep(
  "the review's spec: comments a person without write access wrote, and status lines",
  () => {
    it("leaves out comments from authors without write access, and factory status lines", () => {
      const outsider = "An outsider's opinion.";
      const status = "<!-- factory:status --> Building.";
      const { spec } = collect(
        `Closes #${TICKET}`,
        aTicketWithItsSpec(
          {
            body: "See #157.",
            comments: [
              { author: "CONTRIBUTOR", body: outsider },
              { author: "OWNER", body: status },
            ],
          },
          issueAnswers({
            157: {
              body: "Issue 157's text.",
              comments: [
                { author: "NONE", body: outsider },
                { author: "MEMBER", body: status },
              ],
            },
          })
        )
      );

      expect(spec).toContain("Issue 157's text.");
      expect(spec).not.toContain(outsider);
      expect(spec).not.toContain("A passer-by on the spec.");
      expect(spec).not.toContain(status);
    });
  }
);

describeWhereBashRunsTheStep(
  "the review's spec: a linked comment it leaves out",
  () => {
    it("names a linked comment it leaves out, without its text", () => {
      const { status, part, spec } = collect(
        `Closes #${TICKET}`,
        aTicketWithItsSpec(
          {
            body: `https://github.com/${REPO}/issues/157#issuecomment-11 and https://github.com/${REPO}/issues/158#issuecomment-12`,
          },
          {
            "issues/comments/11": asComment({
              id: 11,
              author: "NONE",
              body: "An outsider's opinion.",
            }),
            "issues/comments/12": asComment({
              id: 12,
              author: "OWNER",
              body: "<!-- factory:status --> Building.",
            }),
          }
        )
      );

      expect(status).toBe(0);
      expect(part("11 on #157")).toContain("issuecomment-11");
      expect(part("12 on #158")).toContain("issuecomment-12");
      expect(spec).not.toContain("An outsider's opinion.");
      expect(spec).not.toContain("<!-- factory:status -->");
    });
  }
);

describeWhereBashRunsTheStep(
  "the review's spec: which links it follows",
  () => {
    it("brings the one comment a link names, and nothing from another repository", () => {
      const { part, headings, calls } = collect(
        `Closes #${TICKET}`,
        aTicketWithItsSpec(
          {
            body: `The decision: https://github.com/${REPO}/issues/157#issuecomment-7655914968. Also other/repo#159 and https://github.com/other/repo/issues/160.`,
          },
          {
            "issues/comments/7655914968": asComment({
              id: 7655914968,
              author: "OWNER",
              body: "We decided this.",
            }),
            ...issueAnswers({ 157: { body: "The whole of 157." } }),
          }
        )
      );

      expect(part("#157")).toContain("We decided this.");
      expect(part("#157")).not.toContain("The whole of 157.");
      expect(headings.join("\n")).not.toMatch(/#159|#160/);
      expect(calls).not.toMatch(/issues\/(157|159|160)\b(?!\/parent)/);
    });

    it("does not follow a link inside a linked issue or the spec", () => {
      const { status, calls, headings } = collect(
        `Closes #${TICKET}`,
        aTicketWithItsSpec(
          { body: "See #157." },
          issueAnswers({
            157: {
              body: "Issue 157 names #171.",
              comments: [{ author: "OWNER", body: "And #172." }],
            },
          })
        )
      );

      expect(status).toBe(0);
      expect(headings.join("\n")).not.toMatch(/#17[012]/);
      expect(calls).not.toMatch(/issues\/17[012]/);
    });
  }
);

describeWhereBashRunsTheStep("the review's spec: each part once", () => {
  it("gives each linked issue once, and neither the ticket nor its spec again", () => {
    const { status, headings, calls } = collect(
      `Closes #${TICKET}`,
      aTicketWithItsSpec(
        {
          body: `See #157, #157 again, ${REPO}#157, #${TICKET} and #${SPEC}.`,
          comments: [
            {
              author: "OWNER",
              body: `https://github.com/${REPO}/issues/157#issuecomment-11 and #${SPEC}.`,
            },
          ],
        },
        issueAnswers({ 157: { body: "Issue 157's text." } })
      )
    );

    expect(status).toBe(0);
    expect(headings.filter((h) => h.includes("#157"))).toHaveLength(1);
    expect(headings.filter((h) => h.includes(`#${TICKET}`))).toHaveLength(1);
    expect(
      headings.filter((h) => new RegExp(`#${SPEC}(?!\\d)`).test(h))
    ).toHaveLength(2);
    expect(calls).not.toContain("issues/comments/11");
    expect(calls.match(/issues\/157$/gm)).toHaveLength(1);
  });
});

describeWhereBashRunsTheStep(
  "the review's spec: a ticket with no parent, and a linked issue it cannot read",
  () => {
    it("gives the ticket alone when it has no parent, and passes", () => {
      const { status, part, headings, calls, spec } = collect(
        `Closes #${TICKET}`,
        {
          ...issueAnswers({ [TICKET]: { body: "A ticket built alone." } }),
          [`issues/${TICKET}/parent`]: {
            error: "gh: No parent issue found (HTTP 404)",
          },
        }
      );

      expect(status).toBe(0);
      expect(part(`#${TICKET}`)).toContain("A ticket built alone.");
      expect(headings).toEqual([
        expect.stringContaining(`#${TICKET}`),
        "# Parent spec",
      ]);
      expect(spec).not.toContain("HTTP 404");
      expect(calls).not.toContain("sub_issues");
    });

    it("names a linked issue it cannot read, and passes", () => {
      const { status, part } = collect(
        `Closes #${TICKET}`,
        aTicketWithItsSpec({ body: "See #404." })
      );

      expect(status).toBe(0);
      expect(part("#404")).toContain(`https://github.com/${REPO}/issues/404`);
      expect(part("#404")).toContain("HTTP 404");
    });
  }
);

describeWhereBashRunsTheStep(
  "the review's spec: a parent it cannot read, and no ticket",
  () => {
    it("names a parent it cannot read, and passes", () => {
      const { status, part, headings } = collect(`Closes #${TICKET}`, {
        ...issueAnswers({ [TICKET]: { body: "The ticket's own text." } }),
        [`issues/${TICKET}/parent`]: {
          error: "gh: Server Error (HTTP 502)",
        },
      });

      expect(status).toBe(0);
      expect(part(`#${TICKET}`)).toContain("The ticket's own text.");
      expect(headings).toHaveLength(2);
      expect(headings[1]).not.toContain(`#${TICKET}`);
      expect(part(headings[1].slice(2))).toContain("HTTP 502");
    });

    it("names a parent whose comments it cannot read, and passes", () => {
      const { status, part } = collect(
        `Closes #${TICKET}`,
        aTicketWithItsSpec(
          {},
          {
            [`issues/${SPEC}/comments`]: {
              error: "gh: Server Error (HTTP 502)",
            },
          }
        )
      );

      expect(status).toBe(0);
      expect(part(`#${SPEC}`)).toContain("HTTP 502");
      expect(part(`#${SPEC}`)).not.toContain("The spec's own text");
    });

    it("still says no spec is available when the pull request closes no ticket", () => {
      const { status, spec, calls } = collect("A change with no ticket.", {});

      expect(status).toBe(0);
      expect(spec).toMatch(/^No spec available/);
      expect(calls).not.toContain("issues/");
    });
  }
);
