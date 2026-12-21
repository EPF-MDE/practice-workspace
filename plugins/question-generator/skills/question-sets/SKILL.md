---
name: question-sets
description: "Write each Student's Eval question set, check it with the Engine's validator, post it with the Engine command and export it as Markdown. Use when the Instructor asks for the Eval's questions of the whole Roster, or to regenerate those of the Students named."
argument-hint: "[every Student | <login>,<login>]"
disable-model-invocation: true
---

The Instructor has asked for **question sets**: for each Student, the questions of their Eval, every Competency, as one Store entry. You run from the Instructor's own Course repository: its material and its Students live there, and this plugin holds none of them.

Four rules hold everywhere:

- **The Engine command is the only writer.** `gh` only reads. A set reaches the Store through `python -m app.posting question-sets`, never through `gh`.
- **Nothing is posted that the validator did not pass.** Only the files `python -m app.validator` writes are posted.
- **No made-up set.** A Student without an Evidence reading record, or whose set the validator cannot build, gets no set, and the report names them.
- **The Instructor reviews nothing** unless the report shows a failure: the validator stands in for that review.

## 1. Gather what every Student shares

1. **The Course folder.** Its settings give the Scale, in order, whose last level is the top level, and the Calendar: turn the Reading Day, set in the Course's time zone, into one UTC instant. Before that instant, say that the questions are written after it, and stop. Its `eval.toml` gives the Eval's date, per Group its session time, its common question per Competency, with the point it is on, and its changed constraint, with the Competency it points towards, and the question type for each level of the Scale. Without `eval.toml`, the Course has no Eval: say so, and stop.
2. **The Store and its settings**: the repository (`WORKSPACE_REPOSITORY`), label (`WORKSPACE_STORE_LABEL`), Store App (`WORKSPACE_STORE_APP_SLUG`) and data branch (`WORKSPACE_DATA_BRANCH`, `workspace-data` by default).
3. **The Engine**: a checkout of practice-workspace on the Instructor's machine, at the version the plugin's README names or later, with its settings filled in for this Course, the Course folder and the Store App's key included. Check that both commands answer from its `backend/`:

   ```sh
   uv run python -m app.validator --help
   uv run python -m app.posting question-sets --help
   ```

   Ask the Instructor for whatever you cannot find.
4. **The Students.** "Every Student", the default, is the whole Roster. A list names the Students to regenerate: those only, and the others' sets stay as they are. Take each Student's numeric GitHub id, login and Group from the Roster. A name that is not on the Roster goes in the report as failed. Confirm the list with the Instructor.
5. **The Group sessions.** A set is used only if it is in the Store when its Group's session opens: one posted later is not used in that session. The Course folder gives the Eval's date and no time per Group. On that date or later, in the Course's time zone, ask the Instructor which Groups' sessions have already opened: tell them that those Students' sets would not be used, and leave them out unless the Instructor says to go on.
6. **The working folder**, new for this run and outside every repository (`git -C <folder> rev-parse` fails there): `records/`, `written/`, `checked/` and `export/`. It holds Students' personal data: give the Instructor its path, to delete once the grades are final.

## 2. Sort the Students

For each Student, read their latest `evidence-record` in the Store, as [reading-the-store.md](./reading-the-store.md) says, and put them in one group:

- **no record**: nothing is written for them. Their name goes in the report, under failed, with "no Evidence reading record".
- **proposed**: their record is not validated yet. Their set is written from the proposal, and the report says so: when the Instructor changes a level or a Band, their set is to be written again, before their Group's session.
- **validated**.

A Student whose Store you could not read is **failed**, with the error. Go on with the others.

## 3. Write one set per Student, in subagents

For each Student with a record, start one subagent with the `question-generator:question-writer` agent, several at once. Give each:

- the Student's numeric GitHub id, login and Group;
- the absolute path of this skill's folder, whose [reading-the-store.md](./reading-the-store.md) and [writing-a-set.md](./writing-a-set.md) it follows;
- the Course folder's path, and the Reading Day's instant;
- the Store's repository, label, Store App login and data branch;
- the working folder's path.

Each writes `records/<login>.json` and `written/<login>.json`, and answers with a short note. A subagent that fails or leaves a file out puts its Student in **failed**; the others go on.

## 4. Check every set with the validator

From the Engine's `backend/`, naming the Students whose two files are there:

```sh
uv run python -m app.validator <working folder>/written --records <working folder>/records --out <working folder>/checked --only <login>,<login>
```

It writes to `checked/` each set that passes, after replacing each question that fails with its fallback question, and prints each replacement. A line `<login>: FAILED, <reason>` is a Student whose set cannot be built: they are **failed**, with that reason, and nothing of theirs is posted. Keep every line of its output for the report.

## 5. Post the sets that passed

From the Engine's `backend/`, dry run first, naming only the Students the validator passed:

```sh
uv run python -m app.posting question-sets <working folder>/checked --only <login>,<login> --dry-run
uv run python -m app.posting question-sets <working folder>/checked --only <login>,<login>
```

Each `FAILED` line is that Student's reason: they are **failed**. Never post a file of `written/`, nor one you changed after the validator wrote it: to change a set, write it again in `written/` and check it again.

## 6. Export each set as Markdown

For each Student posted, write `export/<login>.md` from `checked/<login>.json`, the set that was posted: the paper fallback if the Instance goes down. Under a title with the Student's login and Group, one heading per Competency, in order, then the changed constraint; under each, every question in order, as:

```markdown
### Question <number>: <type>, on <point> (<section>)

<wording>

- **Follow-up**: <follow-up, or "none written: the Self-assessment gives no link">
- **Fallback wording**: <fallback wording>
```

No expectation goes in it: it is what can be handed to a Student.

## 7. Report

Short, and every Student asked for is in exactly one of the three lists:

- **done**: the Students whose set was posted, with its version from the command's output; those whose record is only proposed are marked "proposed, not validated".
- **questions replaced**: per Student, each replacement the validator printed, with its reason.
- **failed**: each Student by name, with the reason: no record, their Store unreadable, their subagent, the validator or the post failed, or their Group's session already started.

Then the working folder's path, with `export/`, to delete once the grades are final.
