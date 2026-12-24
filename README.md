# Practice workspace

Each Student of a Course practises its Competencies on their own, one Path at a time. They read the material, answer, and redraw its systems, and they see the Instructor's answer only once their own is stored. They leave with a Self-assessment and an Evidence Plan.

![A Student's Path through C1 of the Demo course](docs/screenshots/2-path.png)

## Who it is for

- **Students**, who walk a Path for each of the Course's three Competencies, C1, C2 and C3.
- **Instructors**, who write a Course's material once, as Markdown in a Course folder, and run the Engine on it.

It was written for the Courses of EPF's MDE programme. It holds none of them: the only Course here is the Demo course, which is wholly fictional.

## A Student's Path

One Step at a time, the Student's own answer before the Instructor's:

```mermaid
sequenceDiagram
    participant Student
    participant Engine
    Student->>Engine: sends their answer to a Step
    Engine-->>Student: stores it, then shows the Instructor's answer
    Student->>Engine: sends their Self-assessment at the end of the Path
    Engine-->>Student: drafts their Evidence Plan
```

## How a Course runs it

The Engine is public; a Course's material is not. Each Course runs its own Instance: a pinned release of the Engine, started on its own Course folder with its own Instance settings ([ADR-0001](./docs/adr/0001-one-public-engine-and-one-instance-per-course.md)).

```mermaid
flowchart LR
    folder["Course folder<br/>(the Course's, private)<br/>course.toml, c1.md, c2.md, c3.md,<br/>drawings/, images/"]
    release["Pinned release<br/>(this repository, public)"]
    settings["Instance settings<br/>(environment)<br/>secrets, GitHub Apps, Store,<br/>PostHog, public URL"]
    instance(["One Instance"])
    students["The Course's Students"]
    folder --> instance
    release --> instance
    settings --> instance
    instance --> students
```

- **Course folder**, named by `WORKSPACE_COURSE_FOLDER`: `course.toml` gives the Course's name, its Groups (name, Group block, Upstream repository), C1–C3's titles and minutes, the Scale, the Close and the Reading Day, and what is read when a Student declares no Evidence Project. Beside it: `c1.md`, `c2.md`, `c3.md`, the drawings and the images, and, optionally, `eval.toml`, which describes the Eval: per Group its common question for each Competency, which asks one thing (one question mark at most, no numbered list), the question type for each level of the Scale, each Competency's minutes, where the break falls, the rules screen and the date.
- **Instance settings**, in the environment: everything that is not the Course's material. Secrets, the GitHub Apps, the Store's repository, PostHog, the public URL and the tldraw licence key.

[`demo-course/`](./demo-course/) is a complete Course folder and shows the format. The Engine refuses to start on a Course folder it cannot serve, and names every problem. To check a folder before an Instance starts on it, run this from `backend/`:

```sh
uv run python -m app verify <course folder>
```

## The Instructor's plugins

This repository is also a Claude Code plugin marketplace, [`.claude-plugin/marketplace.json`](./.claude-plugin/marketplace.json), for what an Instructor runs from their own Course repository, pinned to a tag of this one. It holds two plugins: [`feedback-letter`](./plugins/feedback-letter/), which drafts each Student's Feedback Letter from their Store and publishes it once the Instructor approves it, and proposes the Evidence reading's levels and Provisional Bands for the Instructor to validate; and [`question-generator`](./plugins/question-generator/), which writes each Student's Eval question set, checks it with the validator and posts it.

## Run a release

Each [release](https://github.com/EPF-MDE/practice-workspace/releases) attaches one artefact, `practice-workspace-<version>.tar.gz`, built and started on the Demo course before it is published. Releases are made with [Changesets](https://github.com/changesets/changesets) ([ADR-0021](./docs/adr/0021-a-release-is-the-merge-of-the-version-pr-which-changesets-keeps-open.md)): each pull request adds a changeset, and its notes are the version's section of [`CHANGELOG.md`](./CHANGELOG.md), which the Release repeats. An entry a Course must act on has a paragraph starting **For a Course:**, to decide whether to move a pin. The notes of v0.2.0 and earlier are in [`docs/releases/`](./docs/releases/).

```mermaid
flowchart LR
    prs["Pull requests,<br/>each with a changeset"] --> versionpr["Version PR:<br/>version and CHANGELOG.md"] --> merge["A person merges it"] --> tag["Version tag"] --> check["Notes in CHANGELOG.md"] --> build["Build the artefact"] --> health["Start it on the Demo course,<br/>ask /api/health"] --> release["GitHub Release"]
```

To release, merge the Version PR, "Version Packages" on `changeset-release/main`, which `version.yml` keeps up to date after every merge on `main`: `gh pr merge <number>`, best with the merge queue empty, since each merge on `main` regenerates it. Once it merges, the same `version.yml` run pushes the tag `v<version>`, builds the artefact, starts it on the Demo course and publishes the Release, in about two minutes.

If no tag appears after it merges, another changeset reached `main` first, or a newer run replaced the waiting one, and the action prepared the next version instead; or it only warned that it could not create the tag. Re-run the Version workflow's run for the merge commit.

If the tag is there but the Release is not, the build, the health check or the release failed after the tag. Fix the cause outside the repository if there is one (a runner, a download), then open that Version run and choose **Re-run failed jobs**: it builds the same tag again, for the same version, and leaves the tag where it is. **Re-run all jobs** builds nothing, since the tag exists. GitHub allows a rerun for 30 days. If the `version` job itself failed after pushing the tag, so no build job ran, delete the tag and choose **Re-run all jobs**: the action tags the same commit again and builds it. Past the 30 days, or when the tagged commit itself cannot build, the tag never gets a Release: delete it, merge a fix with a changeset, and release the next version.

| In the artefact | What it is                                                      |
| --------------- | --------------------------------------------------------------- |
| `app/`          | The back end                                                    |
| `static/`       | The front end's build, served by the back end                   |
| `vendor/`       | The back end's Python packages, for Python 3.13 on x86_64 Linux |
| `REVISION`      | The version and commit, answered by `/api/health`               |

It holds no Course folder. To run it, a Course needs Python 3.13, its Course folder and its Instance settings, and nothing else:

```sh
tar -xzf practice-workspace-v0.2.1.tar.gz
cd practice-workspace-v0.2.1
export WORKSPACE_COURSE_FOLDER=/path/to/course-folder   # and every other Instance setting
PYTHONPATH=vendor python3.13 -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

`GET /api/health` answers `{"status":"ok","revision":"v0.1 <commit>"}` once it serves.

## Run the Demo course

You need Node 24 and [uv](https://docs.astral.sh/uv/).

```sh
npm run setup
npm run demo
```

Then open <http://localhost:8000/auth/login?github_id=1001> to sign in as a fictional Student. Any id in [`demo-course/roster.csv`](./demo-course/roster.csv) works, and <http://localhost:8000/auth/login?github_id=9001> signs in as the Instructor, who opens each Group's session of the Eval; a Student follows theirs at <http://localhost:8000/eval>. Sign-in is faked, and nothing is kept once the server stops.

## Rehearse the Eval

After `npm run setup`, `npm run rehearse` measures how long an Eval answer takes to get its Proposal, with the real Claude Code. It needs Claude Code installed and signed in, and it uses your subscription. It starts the Demo course on a free port with 17 fictional Students in one Group, opens their session, starts the `propose-levels` command, and sends their 17 answers to the [Common question](./scripts/rehearsal/common-question.json). One answer tries to manipulate Claude.

```sh
npm run rehearse                  # the 17 answers at once
npm run rehearse -- --over 300    # spread over 5 minutes
```

It prints, for each answer, the time from sent to shown on the Dashboard, and how that splits between waiting for a batch, Claude and the 3 seconds between two Proposals; then each batch's size, duration and tokens. A Dashboard open in a browser asks every 10 seconds, so add up to 10 seconds to what it prints. The Instance is left running, with the address where you read the Proposals. Ctrl-C stops it.

## Screenshots

After `npm run setup`, `npm run screenshots` builds the front end, starts the Demo course on a free port with fake sign-in, walks a Path with [agent-browser](https://github.com/vercel-labs/agent-browser), and saves the screenshots below to [`docs/screenshots/`](./docs/screenshots/). If agent-browser finds no Chrome, `npx agent-browser install` downloads one.

The home page, with the Student's three Competencies:

![The home page: the Student's Competencies, one open](docs/screenshots/1-home.png)

A Step after the Student's own answer: the Instructor's answer shows.

![A Step after the Student's own answer: the Instructor's answer shows](docs/screenshots/3-answer-after-your-own.png)

A drawing Step: the Example Drawing, then the Student's canvas.

![A drawing Step: the Example Drawing and the Student's canvas](docs/screenshots/4-drawing.png)

The closing step: the Self-assessment, which drafts the Evidence Plan.

![The closing step: the Self-assessment](docs/screenshots/5-self-assessment.png)

A Competency Check after the Student's Send: the correct option in green, their wrong one in red.

![A Competency Check after the Send: the correct option and the Student's wrong one](docs/screenshots/6-check-sent.png)

## Working on it

Read [CLAUDE.md](./CLAUDE.md). `npm run check` runs everything, and a pre-commit hook runs its fast part. The words are in the glossaries [GLOSSARY-MAP.md](./GLOSSARY-MAP.md) lists, the decisions in [docs/adr/](./docs/adr/).

## Credits

The guardrail and the software factory come from the [Software Factories for Real Engineers](https://www.aihero.dev/cohorts/software-factories-for-real-engineers-xdy1m) cohort's repository, [ai-hero-dev/cohort-005-project@4339a30](https://github.com/ai-hero-dev/cohort-005-project/tree/4339a3095c5d85e4fb2b3b60ff6c1e6d18147180), with CI on every pull request on top. From it:

- copied: the `code-review`, `pr` and `retro` skills in `.claude/skills/`, the `.sandcastle/` folder, the `agent-implement`, `agent-review`, `agent-explore` and `agent-implement-spec` workflows, `scripts/check-file-tokens.js` and `lint-rules/input.js` (with the glossary's words);
- adapted: `tsconfig.json`, `scripts/pre-commit.sh` (with the back end's jobs added) and the rules in [CODING_STANDARDS.md](./CODING_STANDARDS.md).

The `pr` skill's menu of visuals for its Summary section comes from [Dex Horthy](https://github.com/dexhorthy)'s [`show-me`](https://github.com/humanlayer/skills/blob/main/plugins/show-me/skills/show-me/SKILL.md) skill (HumanLayer), copied almost word for word.

## Licence

[MIT](./LICENSE).
