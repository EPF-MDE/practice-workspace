# The `feedback-letter` plugin

A Claude Code plugin for the Instructor: it drafts each Student's Feedback Letter from their Store, one subagent per Student, and publishes each letter only once the Instructor approves it in the chat. It builds version 1, the hints sent before the Reading Day, with each Competency's Provisional Band: the Band the Student's Self-assessment gives, as the letter corrects it, which the Eval will confirm or move.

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

## What is in it

```text
plugins/feedback-letter/
├── .claude-plugin/plugin.json
├── agents/letter-drafter.md          # drafts one Student's letter, publishes nothing
└── skills/feedback-letter/
    ├── SKILL.md                      # gathers, starts the drafters, asks approval, publishes
    ├── letter-v1.md                  # version 1's shape and entries, and what never goes in a letter
    ├── band-rule.md                  # the one rule from the levels of a Competency's points to a Band
    └── reading-the-store.md          # how to read a Student's Sends with gh
```
