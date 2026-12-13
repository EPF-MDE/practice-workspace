---
name: evidence-reading
description: "Propose each Student's Reading Day levels and Provisional Bands just after the Reading Day, then record the Instructor's validation or corrections."
argument-hint: "[propose | validate] [every Student | <logins>]"
disable-model-invocation: true
---

The Instructor has asked for the **Evidence reading**: for each Student, one **record** in the Store holding a Reading Day level per point, with its reason, and a Provisional Band per Competency. You run from the Instructor's own Course repository; its material and its Students live there, and this plugin holds none of them.

Two branches, by what the Instructor asked:

- **propose**, the default: steps 1 to 5. One run covers the whole Roster ("every Student") or only the Students named.
- **validate**, show the proposals and record the Instructor's answer: step 1, then [validating.md](./validating.md), then step 5.

Two rules hold everywhere. **The Engine command is the only writer**: `gh` only reads. **Only the Instructor validates**: a record is marked `validated` after their explicit approval in this chat of the levels and Bands they were shown, and is `proposed` in every other case.

## 1. Gather what every Student shares

1. **The Course folder.** Its settings give the Scale, in order, and the Calendar: turn the Reading Day, set in the Course's time zone, into one UTC instant. Before that instant, say that the reading starts after it, and stop. Its Competency files give each Competency's points, each with its Band, statement and `proof`, as in `::: point {#C1.a band=Basic}`. Points inside a Group's block are that Group's only.
2. **The Banding Anchors**, what the Instructor reads evidence against to set a Band. Look for each point's in the Course folder, then in the rest of the repository; ask the Instructor where they are if you find none. A point that still has none is proposed from its statement and `proof`, and named in the report.
3. **The Store and its settings**: the repository (`WORKSPACE_REPOSITORY`), label (`WORKSPACE_STORE_LABEL`), Store App (`WORKSPACE_STORE_APP_SLUG`) and data branch (`WORKSPACE_DATA_BRANCH`, `workspace-data` by default).
4. **The Engine**: a checkout of practice-workspace on the Instructor's machine, at the version the plugin's README names or later, with its settings filled in. Check that `uv run python -m app.posting records --help` answers from its `backend/`. Ask the Instructor for whatever you cannot find.
5. **The Students**, from the Roster: numeric GitHub id, login, Group, and the Evidence Project the Roster names, if any. A name that is not on the Roster goes in the report as failed.
6. **The Band rule's reach.** Check each Competency, as each Group sees it, against "When it applies" in [band-rule.md](../feedback-letter/band-rule.md). Where the rule gives no Band, tell the Instructor now: completing the points in the Course folder is the repair. If they go on without it, the levels are still proposed, and each Student concerned is **held back**: the Engine takes no record without a Band for every Competency, and you invent none.
7. **The working folder**, new for this run and outside every repository (`git -C <folder> rev-parse` fails there): `facts/`, `proposed/`, `held-back/`, `validated/`, and `course.md`, which holds what 1 and 2 gave for every point, with its Group when it is one Group's only, the Scale and the Reading Day's instant. It holds Students' personal data: give the Instructor its path, to delete once the grades are final.

Done when `course.md` has every point of every Competency, each with its Band, statement, `proof`, and its Banding Anchor or the words "no Banding Anchor".

## 2. Sort the Students

For each Student, read their issues in the Store as [stored-evidence.md](./stored-evidence.md) says, and put them in exactly one group. The first that fits wins:

| What the Store holds | Group |
| --- | --- |
| A latest `evidence-record` marked `validated` | **already validated**: left untouched, and the report says so |
| For some Competency, an Evidence Project that is not a GitHub repository: another link, or a GitLab project | **without a record**: its reading is not built. A record made from the rest would fix what every later record rests on |
| No Evidence Project for any Competency | **without a record**: nothing to read |
| No record yet, and a GitHub Evidence Project with no stored reading, or one last checked before the Reading Day | **without a record**: the Repository reading's batch has to run first |
| Anything else | **to propose** |

A Student whose Store you could not read is **failed**, with the error. Go on with the others.

## 3. Propose, one subagent per Student

For each Student to propose, start one subagent with the `feedback-letter:level-proposer` agent, several at once. Give each:

- the Student's numeric GitHub id, login and Group, and the Evidence Project the Roster names;
- the Store's repository, label, Store App login and data branch;
- the working folder's path;
- the paths of [gathering-facts.md](./gathering-facts.md), [proposing-levels.md](./proposing-levels.md), [stored-evidence.md](./stored-evidence.md) and [band-rule.md](../feedback-letter/band-rule.md).

Each first writes `facts/<login>.json`, then, from that file alone, the record: `proposed/<login>.json`, or `held-back/<login>.json` when a Competency has no Band. A subagent that fails or leaves no file puts its Student in **failed**; the others go on.

Then check each record yourself, against `facts/<login>.json` and `course.md`:

- every point of the Student's Group is there once, with a level on the Scale, a reason and a verification;
- a point at the lowest level is `declared, not verified`; one at the top level is `proven`, by a fact credited to the Student and dated by the Reading Day;
- no level is above the one the Student gave, and one they did not rate is at the lowest;
- each Band is what band-rule.md gives for those levels;
- no reason quotes or paraphrases a Banding Anchor.

Send a record that misses one back to its subagent, with what to repair. Done when every Student to propose has a checked record or a reason for having none.

## 4. Post the proposals

From the Engine's `backend/`, dry run first, always naming the Students whose record you checked:

```sh
uv run python -m app.posting records <working folder>/proposed --only <login>,<login> --dry-run
uv run python -m app.posting records <working folder>/proposed --only <login>,<login>
```

The dry run checks the files alone. The real run can still refuse a Student, such as one validated meanwhile: each `FAILED` line is that Student's reason. Repair a file the dry run refuses, and post the others without waiting for it.

## 5. Report

Every Student asked for is in exactly one of the first four lists, with the reason where there is one:

- **proposed**, with their Bands;
- **validated**, now or already before this run and left untouched;
- **failed**;
- **without a record**, held back included: for those, the Competency that has no Band, and where the levels wait.

Then, for the Instructor to act on:

- each point **to decide**: declared with something the subagent could not read, such as a video, with its link;
- each link that did not open, and each point not rated, or rated at the lowest level, for which a fact was found;
- each point without a Banding Anchor;
- each Student whose **questions are to be generated again**, because this run's validation changed a level or a Band.

After a proposal, say how to validate: `/feedback-letter:evidence-reading validate`.
