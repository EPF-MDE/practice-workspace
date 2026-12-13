# Validating the proposals

## 1. Find what there is to validate

For each Student asked for, read their latest `evidence-record` as [stored-evidence.md](./stored-evidence.md) says.

- `proposed`: to show.
- None in the Store: look for `held-back/<login>.json` in the working folder of the proposal run, whose path the Instructor has. With neither, the Student goes in the report as without a record.
- Already `validated`: say so and leave it, unless the Instructor named this Student in order to correct it.

## 2. Show, then wait

For each Student, show every Competency: its Provisional Band, and for every point its level as the Scale labels it, its verification and its reason; or that there was nothing to read. Put first what they have to look at: a point lowered from the top, one nobody could read, "Solid, to be justified", a Competency with no Band. Then wait. The Instructor answers, for each Student:

- **approve**: the record as shown;
- **correct**: a level, with their reason, or a Band;
- **leave**: nothing is written, and the proposal stands.

One answer may cover several Students when it names them or says all, and covers only those already shown in full. Silence, "looks good so far" or an approval given before the showing approves nobody: ask.

## 3. Apply a correction

- **A level**: replace it, and make the reason the Instructor's. Where their words quote a Banding Anchor, reword them from the point's `proof`. At the lowest level, the verification is `declared, not verified`. At the top level it has to be `proven`: ask what proof they saw, and put it in the reason. In between, it changes only if they say so. Then work the Band out again by [band-rule.md](../feedback-letter/band-rule.md).
- **A Band**: it stands as they set it, whatever the rule gives, and however the levels change in the same answer or later, until the Instructor changes it. The record has no field for this, so end the reason of the Competency's first point with: "Provisional Band set by the Instructor: <Band>. <their reason>". A stored record with that sentence has a Band set by hand: keep both, the sentence last even when that point's reason is replaced, and tell the Instructor what the rule would give.
- **A Competency with no Band**: only the Instructor can give it one, in the same way. Without it, the Student stays held back.

Show the corrected Competency again, and wait for its approval: the Band worked out again is part of what they approve.

## 4. Post the validation

Write each approved record, whole, to `validated/<login>.json` with `standing` at `validated`, its `copied_readings` or `nothing_to_read` as they were. Compare it with the one it supersedes: a level or a Band that differs puts the Student on the list whose questions are to be generated again.

Just before posting, read the Student's latest record once more. If its version is no longer the one you showed, show the new one and ask again. Then, from the Engine's `backend/`, naming only the approved Students:

```sh
uv run python -m app.posting records <working folder>/validated --only <login>,<login> --dry-run
uv run python -m app.posting records <working folder>/validated --only <login>,<login>
```

It is a new record, which supersedes the proposal; the proposal stays readable by its version. A `FAILED` line is that Student's reason, and leaves them unvalidated.
