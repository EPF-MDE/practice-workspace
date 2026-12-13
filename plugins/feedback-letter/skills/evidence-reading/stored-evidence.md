# What the Store holds for the Evidence reading

[reading-the-store.md](../feedback-letter/reading-the-store.md) says how to find a Student's issues, read their Sends and tell a Send from any other comment. Read it first; its "send date" is here the Reading Day's instant.

## As of the Reading Day

From the Sends created at or before that instant: the latest `self-assessment` per Competency, which gives each point's level and link, and the Evidence Project per Competency, as that file works it out. Its "What the copies read" gives a declaration's fields. A declaration with a `repository_path` and the host `github`, or no host, is a GitHub repository. Any other is read through a Copied reading.

## The record

Its Send has the kind `evidence-record` and `competency` null; the JSON below is its payload, and the whole of the file you write. It is written after the Reading Day, so the cut-off above does not apply to it: the latest by date is the Student's record, and the earlier ones stay readable by their `version`. A new proposal starts from the facts: of a record still `proposed`, it reads `readings` alone, and ignores the levels and their reasons.

```json
{
  "standing": "proposed",
  "copied_readings": ["copied-readings/<login>/<file>.json"],
  "competencies": [
    {
      "competency": "C1",
      "points": [
        {"point": "C1.a", "level": "<an id of the Scale>", "reason": "…", "verification": "proven"}
      ],
      "provisional_band": "Basic"
    }
  ]
}
```

- `standing`: `proposed` or `validated`.
- `copied_readings`: the path of each Copied reading the levels rest on; left out when there is none. The Engine keeps the list of the record before when a file gives none.
- `verification`: `proven` or `declared, not verified`.
- `provisional_band`: `Resit/Not Evaluable`, `Needs Work`, `Basic`, `Solid, to be justified`, `Solid` or `Outstanding`.
- Every Competency, and every point of the Student's Group, exactly once. The Engine drops any other field without a word, so nothing else is kept.
- A stored record also has `readings`, which the Engine fills in itself: leave it out of the files you write.
- For a Student who gave nothing to read, the whole file is `{"standing": "proposed", "nothing_to_read": true}`. The Engine refuses it when a reading of theirs is stored.

## The Repository reading

On the data branch, one file per Student and repository, where "What the copies read" in [reading-the-store.md](../feedback-letter/reading-the-store.md) says. The Student's first record freezes a copy, and every later record rests on it: once a record exists, read each of its `readings` at its own `path` and `commit`, and nothing from `repository-readings/`.

```sh
gh api "repos/$REPOSITORY/git/trees/$DATA_BRANCH?recursive=1" --jq '.tree[].path'
gh api "repos/$REPOSITORY/contents/$FILE?ref=$DATA_BRANCH_OR_COMMIT" --jq '.content' | base64 -d
```

In a reading: `last_checked_at`; `empty`, true for a repository with no work in it; and per Competency, `facts`, each with its `point`, `text`, `link`, `credited_to` (`student`, or the course branch or person the work belongs to) and dates inside `detail`; `nothing_found`, the points looked for without success; `not_visible`, the points a repository cannot show.

## The Copied readings

What the `copy-evidence` skill read, from a copy on the Instructor's machine, of a link that is not a repository the Practice workspace reads. On the data branch, where "What the copies read" in [reading-the-store.md](../feedback-letter/reading-the-store.md) says, and read with the same commands. Take the current one of each link, when its `copied_at` is at or after the Reading Day: the Engine refuses an earlier one. A path names one exact Copied reading for good, so a record's `copied_readings` are read as they are, with no commit.

["What a version 2 letter reads"](../feedback-letter/reading-the-store.md#what-a-version-2-letter-reads) gives its link and its facts' fields. This step also reads `copied_at`; `competencies`, those it was read for; and each fact's `tied_by`: `voice`, `account`, `commits`, or absent when nothing ties it to anyone.
