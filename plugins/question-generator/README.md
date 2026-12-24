# The `question-generator` plugin

A Claude Code plugin for the Instructor: with one command, it writes the Eval's question set of every Student of the Roster, or of the Students named, one subagent per Student. It checks each set with the Engine's validator, posts the sets that pass to the Store with the Engine command, exports each as Markdown, and ends on a short report. Why the questions are generated and checked with no review of the Instructor is the Engine's [ADR-0025](../../docs/adr/0025-the-evals-questions-are-generated-from-the-course-folder-and-checked-by-the-validator-follow-ups-are-written-ahead-and-on-the-day-ai-only-proposes-levels-in-batches.md).

It holds no course. The Course folder, with its Eval, its points and their Banding Anchors, stays in the Instructor's own Course repository, which the plugin reads when it runs from there.

## Install, pinned to a tag

From the Course repository, add this repository's marketplace at a version tag, then install the plugin from it:

```sh
claude plugin marketplace add "https://github.com/EPF-MDE/practice-workspace.git#<tag>"
claude plugin install question-generator@practice-workspace
```

To pin it for everyone who opens the Course repository, put the same in its `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "practice-workspace": {
      "source": {
        "source": "github",
        "repo": "EPF-MDE/practice-workspace",
        "ref": "<tag>"
      }
    }
  },
  "enabledPlugins": { "question-generator@practice-workspace": true }
}
```

Moving to a later version is changing the tag.

## Run it

```text
/question-generator:question-sets every Student
/question-generator:question-sets <login>,<login>
```

Run it from the Course repository, once the Evidence reading has proposed each Student's levels and Provisional Bands, just after the Reading Day. With no Student named, it writes the set of every Student of the Roster. With a list, it writes those Students' sets again, and leaves the others as they are: do that when the Instructor changes a level or a Band.

**Regenerate only before the Group session opens.** The Instance reads each Student's set when their Group's session opens, and serves that one until it closes: a set written later is not used in it. The skill leaves out, unless told to go on, the Students whose Group's session has already started.

It needs:

- **an Engine version that knows question sets**, on both sides: the Instance, which serves them, and a checkout of this repository on the Instructor's machine, at the same version or later, with its settings filled in for the Course and the Store App's key, as for `python -m app read-repositories`. The skill checks each set with `python -m app.validator` and posts it with `python -m app.posting question-sets`, never with `gh`. Both arrive in the first version after 0.2.2.
- the Course folder with its `eval.toml`, and each point's Banding Anchors in its `::: instructor` block.
- each Student's Evidence reading record in the Store, proposed or validated. A Student whose record is only proposed gets a set, and the report says so. A Student with no record gets none, and the report names them.
- `gh` signed in with read access to the Instance's Store repository and to the links the Students gave.

## What it does

1. Sorts the Students by their Evidence reading record: none, proposed or validated.
2. Starts one subagent per Student with a record. It reads only that Student's Store, their latest Self-assessment as of the Reading Day, their Evidence Plan and Evidence Project, their record and the facts it rests on, and the Course folder for their Group, and writes their set: per Competency, the Common question, two drawn questions, the one closest to the course material first, and, when the Provisional Band reads "Solid, to be justified", a _justification_ question; each asking for one thing, with every field of the question record, and its Follow-up written ahead.
3. Checks every set with the validator, which replaces each question that fails with its Fallback question. A set it cannot build is not posted.
4. Posts the sets that passed, a dry run first.
5. Exports each posted set as Markdown, its questions, Follow-ups and fallback wordings, to a folder outside any repository: the paper fallback if the Instance goes down.
6. Reports the Students done, the questions replaced and the Students who failed, each by name.

The working folder, made outside every repository, holds Students' personal data: the skill gives its path, to delete once the grades are final.

## What is in it

```text
plugins/question-generator/
├── .claude-plugin/plugin.json
├── agents/
│   └── question-writer.md        # writes one Student's set, posts nothing
└── skills/
    └── question-sets/
        ├── SKILL.md              # sorts the Students, starts the writers, checks, posts, exports, reports
        ├── reading-the-store.md  # what a set reads of a Student's Store, and the record as the validator reads it
        └── writing-a-set.md      # the question record, the order, the wordings and the Follow-ups
```
