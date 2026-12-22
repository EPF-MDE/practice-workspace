# Practice workspace

The public engine a course runs so that each Student practises its Competencies, one Path at a time. It holds no course: never commit a real course's material, a Student's name or data, or an answer to a Step. The Demo course is the only course here.

## Read first

- [GLOSSARY-MAP.md](./GLOSSARY-MAP.md): which glossary holds which words: the engine's, the Repository reading's, the Eval's, the Software Factory's. Use their words, and none on an _Avoid_ list, in code, tests, API and screen text.
- [docs/adr/](./docs/adr/): the decisions, starting with [ADR-0001](./docs/adr/0001-one-public-engine-and-one-instance-per-course.md), why the engine exists.
- [CODING_STANDARDS.md](./CODING_STANDARDS.md): the judgement rules the review checks. Every rule a machine can check is in `npm run check` instead.

## Layout

- `backend/`: one Python package, `app`, run with `uv`. Each subpackage of `app` is a Deep Module, reached from outside only through names not starting with `_`; `tach` enforces it, and import-linter forbids cycles between them.
- `frontend/`: the React front end, built and served by the back end. Each folder under `src/packages` is a Deep Module, reached from outside only through its root files. There are five: `practice`, a Student's home page and their Path through one Competency, reached through `Home.tsx` and `Path.tsx`; `eval`, a Student's Eval page, the Instructor's Group sessions and the Debrief view, reached through `EvalPage.tsx`, `GroupSessions.tsx` and `DebriefView.tsx`; `drawing`, the drawing Steps' canvases, reached through `DrawingBlocks.tsx`; `evidence`, the Evidence panel and the Evidence Project, reached through `EvidencePanel.tsx` and `EvidenceProject.tsx`; and `shared`, only root files, what they all use: `Html.tsx`, the browser's drafts in `drafts.ts`, `errorMessage.ts` and the Path's query keys in `pathKeys.ts`, and the two-column split of a Path's parts, read and act on the left, look up on the right, in `columns.ts`: the Steps' split and the closing step's split sit together there, with the wide-screen breakpoint, so their left column, gap and breakpoint cannot drift apart. No rule says which package may depend on which. Of the boundary rules in `frontend/.dependency-cruiser.cjs`, the front end runs `entrypoint-boundary-from-app` and `entrypoint-boundary-across-packages`; `tests-through-entrypoints` and `tests-folder-is-private` guard nothing until a package has a `tests/` folder, and none has one, as the front end has no unit-test runner. Outside the packages sit the routes and their generated `routeTree.gen.ts`, which imports them where they are, the app's entry `main.tsx` and `index.css`, the app-wide `components/` and `lib/`, which belong to no package, `session.ts`, `course.ts` and the generated `client/`. The Playwright tests in `frontend/tests/` drive the whole app in a browser. Beside `src/`, `frontend/instance.ts` is the local Instance they start, which `scripts/screenshots.js` starts too, and it draws on tldraw through the tests' `tests/helpers/draw.ts`.
- `.sandcastle/`: the Software Factory's agent scripts, run with Sandcastle from the workflows in `.github/workflows/`. `npm run check` type-checks them.

## Verification

`npm run check` runs everything: file size, format, lint, types, boundaries, tests. Run it before you report a change as complete. CI runs it on every pull request, and `main` takes nothing that fails it.

A change that touches the screen: run `npm run screenshots`. It starts the Demo course on its own port with fake sign-in, walks its Path with agent-browser and saves the screenshots to `docs/screenshots/`, which the README shows. Look at them before you report the change, and commit them when the screen changed.

Once per clone and once per worktree: `npm run setup`. It installs the root and front-end `node_modules` and the back end's venv, and the pre-commit hook.

The pre-commit hook runs the fast part of `check` in a few seconds, without the tests. It refuses any file over 5000 tokens, including one you only touched, so editing a large file means splitting it in the same change. Never skip it with `--no-verify`.

Never bypass the hook, and never edit it: `.husky/`, `scripts/pre-commit.sh`, `scripts/check-steps.sh` and `core.hooksPath` are the factory's brakes. Only the Instructor changes them. Leave `.github/` untouched too, unless the ticket explicitly asks for a change there: the Instructor's review before merge is then the guard.

## Changesets

Every pull request adds one changeset, `.changeset/<name>.md`, and Check fails one that has none (ADR-0021). Write it by hand, since `changeset add` is interactive:

```text
---
"practice-workspace": patch
---

What changes, for a Course's maintainer.
```

- `patch`, unless the ticket says the release is a new minor version.
- One that adds or changes a setting, a content directive, an environment variable, stored data or an API has a paragraph starting `**For a Course:**` that says what changed and what to do.
- Nothing a Course or its Students would notice (the factory, tests, internal docs): an empty one, from `npx changeset add --empty`.
- Never edit `CHANGELOG.md` or the version in `package.json` by hand: the Version PR writes them.

## Issue tracker

Issues and specs are GitHub issues on EPF-MDE/practice-workspace, through the `gh` CLI. They are public: write them without any course's Students or answers.
