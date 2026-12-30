# Reading a Student's Store

The Store keeps each Student's record as issues of the Instance's repository, and each Send as one comment on them (the Engine's ADR-0005). You only read it: never edit, label or close a Store issue, nor comment on one, but for a Feedback Letter's mark: of a letter the Instructor approved and reread after its night, or of a link they gave ([publishing.md](./publishing.md)).

## Find the Student's issues

Every Store issue carries the Store's label, and its body holds the marker `<!-- practice-student-id: <id> -->`, with the Student's numeric GitHub id. A Student may have more than one issue: read every issue whose body holds their marker, and merge their comments by date.

```sh
gh api --paginate "repos/$REPOSITORY/issues?labels=$LABEL&state=all&per_page=100" \
  --jq ".[] | select((.body // \"\") | contains(\"<!-- practice-student-id: $ID -->\")) | .number"
```

## Read the Sends

```sh
gh api --paginate "repos/$REPOSITORY/issues/$NUMBER/comments" \
  --jq '.[] | {at: .created_at, login: .user.login, type: .user.type, body}'
```

A comment is a Send only when its author is the Store App, `<slug>[bot]` of type `Bot`, and its body holds a block fenced as ` ```json practice `. Leave out every other comment, and every Send created after the end of the send date in the Course's time zone. The block is one line of JSON:

```json
{"kind": "<kind>", "competency": "C1", "version": 1, "payload": {}}
```

An `answer` or a `question` adds `"step": "<step id>"`; a `drawing` or a `check-points` adds `"drawing": "<drawing id>"`. A payload leaves out every field at its default: a missing `confirmed` or `drafted` is false, a missing `example` or `declaration` is none, a missing `missed_check_points` is empty.

A Student's current state of one kind, for one Competency (and one Step or drawing, where the kind has one), is its latest Send by date.

## What a version 1 letter reads

- **`self-assessment`**, per Competency: `payload.levels` maps each point id to `{level, link}`, `level` an id of the Scale, and `link` the work the Student gives for a point at the top level, which the letter compares with the point's `proof`. A point missing from it is not rated yet, and counts at the lowest level.
- **`answer`**, per Competency and `step`: `payload.fields` maps each field id to what the Student sent. A Competency Check is **missed first time** when the Student's first answer to its Step, the earliest by date (the stored `version` can be wrong: the Engine renumbers them as it reads), chose another option than the Correct option on one of its choice fields; the point it missed is that field's `point=`. A later answer does not undo it.
- **`check-points`**, per Competency and `drawing`: `payload.missed`, the check points of a drawing's Reference Drawing the Student ticked as missed. A `self-assessment`'s `payload.missed_check_points` holds the same, per drawing, when the latest.
- **`evidence-plan`**, per Competency: `payload.text`, the Student's Evidence Plan, one block per point, each opening on the point's id; `payload.confirmed`, whether they confirmed it at the closing step; `payload.drafted`, whether they left the Practice workspace's draft untouched; `payload.example`, what they will show at the Eval; `payload.declaration.url`, the Evidence Project declared with it, if any: for this Competency when `payload.declared_for_this_competency` is true, else for every Competency.
- **`declaration`**, per Competency, or with `competency` null for every Competency: `payload.url`, the Evidence Project the Student declared. An empty `payload` withdraws it.

The Evidence Project for a Competency is the latest one declared for that Competency, else the latest declared for every Competency, else the one the Roster names. A declaration counts here whether it came in a `declaration` Send or with an `evidence-plan`, and a withdrawal undoes only the declarations before it for the same Competency, or for every Competency. A Course whose settings read nothing when a Student declares none has none for them.

## What a version 2 letter reads

- **The record**: the Student's latest `evidence-record` by date, with no cut-off. [stored-evidence.md](../evidence-reading/stored-evidence.md) gives its shape. One that says there was nothing to read holds only `standing` and `nothing_to_read`.
- **The facts, from the exact readings that record names**, even when the Store holds later ones. They are files of the data branch, `workspace-data`:
  - each of its `readings`, a Repository reading, at its own `path` **and** `commit`: per Competency, `facts`, each with its `point`, `text`, `link` and `credited_to`;
  - each of its `copied_readings`, a path that names one copied reading for good, read at the data branch. It holds the `link` copied and `facts`, each with its `point`, what was `seen`, its `file`, its `minute` when it has one, and `credited_to`, as in a Repository reading.

  ```sh
  gh api "repos/$REPOSITORY/contents/$FILE_PATH?ref=$COMMIT" --jq '.content' | base64 -d
  gh api "repos/$REPOSITORY/contents/$COPIED_PATH?ref=workspace-data" --jq '.content' | base64 -d
  ```
- **What the Student declared**: their latest `self-assessment` per Competency created at or before the Reading Day's instant, for each point's level and `link`.

## What a version 3 letter reads

Everything version 2 reads, with no cut-off, then the Eval's Sends. Each of these holds `"competency"`, but a `question-set`, whose `competency` is null.

- **`question-set`**: `payload.questions`, one Question set, each question with its `number`, `competency`, `point`, `reading_day_level` (none when the record gave none), `type` (`show`, `apply`, `course-material`, `common` or `justification`), `section`, `wording`, `expectation`, which maps each level to what it expects, and its Follow-up: `follow_up`, `follow_up_fallback` and `follow_up_link`. A set's version is its place, counting from 1, among the Student's `question-set` Sends by date. The set they sat is the one their Eval answers name; a newer one they never answered is not it.
- **`eval-answer`**, per Competency: `payload.question_set_version` and `payload.question`, the question it answers, by its `number` in that set; `payload.follow_up`, true for the answer to its Follow-up; `payload.text` and `payload.link`, or `payload.dont_know`, true for "I don't know"; `payload.defocus`, each Defocus with its `seconds` and `reason`; `payload.shown_at` and `payload.sent_at`. A Student with no `eval-answer` did not sit the Eval.
- **`proposal`**, per Competency, on one answer, named by the same three fields: `payload.by`, always `AI`; `payload.point`; `payload.level`, a level of the Scale, or `payload.verdict`, `yes` or `not-yet`, for a `justification` question; `payload.quote`, or `payload.quote_dropped`; `payload.borderline`, `payload.strong_after_defocus`, `payload.link_read`; and `payload.summary`, AI's summary of the Student. The latest by date on an answer is the one to show. It is for the Instructor alone.
- **`desk-note`**, per Competency, on one answer, named by the same three fields: `payload.asked`, what the Instructor asked at the desk, and `payload.settled_by`, what settled it. An answer can have several, read in order of date.

A payload leaves out every field at its default here too: on an answer, a Proposal or a Desk note, a missing `follow_up`, `dont_know`, `quote_dropped`, `borderline`, `strong_after_defocus` or `link_read` is false, a missing `text` or Defocus `reason` is empty, a missing `defocus` is no Defocus, and a missing `link`, `level`, `verdict` or `quote` is none; in a question, a missing `reading_day_level`, `section`, `follow_up`, `follow_up_fallback` or `follow_up_link` is none.

## What the copies read

The `copy-evidence` skill reads, besides `self-assessment` above, each declaration, the `payload` of a `declaration` Send or the `payload.declaration` of an `evidence-plan`:

- **`url`**: the link declared.
- **`host`**: `github` or `gitlab` for a repository, whose `repository_path` (`repository` in older Sends) is its `owner/name`; `other` for any other link, which has no path.
- **`what_to_read`** (`note` in older Sends): the "What to read" text, which can hold more links.

A **Repository reading** the Practice workspace stored is a file of the Store's repository, on its `workspace-data` branch: `repository-readings/<login>/<owner>/<name>.json`, with `<owner>/<name>` in lower case, or `repository-readings/<login>.json` in older Stores, for the repository its `student` names. Its `last_checked_at` says when the repository was last opened. A repository with no such file was never read.

A **Copied reading** is a file of the same branch, `copied-readings/<login>/<link>-<date>-<number>.json`: `<link>` is the first 16 hexadecimal characters of the SHA-256 of the link as the Student gave it, whose first 8 end the name of its copy's folder, and `<date>` is its `copied_at`, as `20300115T093000Z`. The current one of a link is the greatest name with that `<link>`.

```sh
gh api "repos/$REPOSITORY/git/trees/workspace-data?recursive=1" \
  --jq '.tree[].path | select(test("^(repository|copied)-readings/"))'
```
