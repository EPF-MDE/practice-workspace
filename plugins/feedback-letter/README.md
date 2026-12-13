# The `feedback-letter` plugin

A Claude Code plugin for the Instructor: it drafts each Student's Feedback Letter from their Store, one subagent per Student, and publishes each letter only once the Instructor approves it in the chat. It builds version 1, the hints sent before the Reading Day, with each Competency's Provisional Band: the Band the Student's Self-assessment gives, as the letter corrects it, which the Eval will confirm or move.

It also copies, just after the Reading Day, what the Students gave to read that is not a repository the Practice workspace reads, and transcribes its videos.

It holds no course. The Course's grid, its rules for the letter and where a letter is published stay in the Instructor's own Course repository, which the plugin reads when it runs from there.

## Install, pinned to a tag

From the Course repository, add this repository's marketplace at a version tag, then install the plugin from it:

```sh
claude plugin marketplace add "https://github.com/EPF-MDE/practice-workspace.git#<tag>"
claude plugin install feedback-letter@practice-workspace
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
  "enabledPlugins": { "feedback-letter@practice-workspace": true }
}
```

Moving to a later version is changing the tag.

## Run it

```text
/feedback-letter:feedback-letter
```

Give it the Students, or "every Student", and the send date. It needs, in the Course repository, `publisher.json` with its `grid`, the Course folder, and the Course's rules for the letter; and `gh` signed in with read access to the Instance's Store repository.

## Propose and validate the Evidence reading's levels

```text
/feedback-letter:evidence-reading propose every Student
/feedback-letter:evidence-reading propose <login>,<login>
/feedback-letter:evidence-reading validate every Student
```

Run it from the Course repository, just after the Reading Day. `propose` compares each Student's facts with the Course's points, one subagent per Student, and posts a Reading Day level per point and a Provisional Band per Competency, marked proposed. `validate` shows them to the Instructor and posts what they approve or correct as a new record, marked validated. A validated Student is left alone by any later proposal.

It needs:

- **the Engine after version 0.2.2**, the first with `python -m app.posting records`: a checkout of this repository on the Instructor's machine, set up as for the Repository reading's batch. The skill posts with that command, never with `gh`.
- the Course folder, with each point's Banding Anchor somewhere in the Course repository. A point without one is still proposed, and named in the report.
- the Repository reading's batch run after the Reading Day: a Student's first record freezes the readings it rests on.
- `gh` signed in with read access to the Instance's Store repository and to the Students' repositories.

A Student whose evidence is not a GitHub repository, or whose Course has a Competency the Band rule does not apply to, gets no proposed record, and the report says why. The working files hold Students' personal data: the skill keeps them outside any repository and gives their path, to delete once the grades are final.

The skill is in `skills/evidence-reading/`, its subagent in `agents/level-proposer.md`. It applies the same [band-rule.md](./skills/feedback-letter/band-rule.md) as the letter.

## What is in it

```text
plugins/feedback-letter/
├── .claude-plugin/plugin.json
├── agents/letter-drafter.md          # drafts one Student's letter, publishes nothing
├── scripts/
│   ├── copies.py                     # keeps the copies and the lists of their files, and deletes them
│   └── transcribe-videos.py          # transcribes a folder's videos and takes their frames
└── skills/
    ├── copy-evidence/SKILL.md        # copies what is not in a repository, and reports
    └── feedback-letter/
        ├── SKILL.md                  # gathers, starts the drafters, asks approval, publishes
        ├── letter-v1.md              # version 1's shape and entries, and what never goes in a letter
        ├── band-rule.md              # the one rule from the levels of a Competency's points to a Band
        └── reading-the-store.md      # how to read a Student's Sends with gh
```
