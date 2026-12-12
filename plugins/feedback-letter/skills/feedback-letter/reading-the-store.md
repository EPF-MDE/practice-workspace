# Reading a Student's Store

The Store keeps each Student's record as issues of the Instance's repository, and each Send as one comment on them (the Engine's ADR-0005). You only read it: never comment on, edit, label or close a Store issue.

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
