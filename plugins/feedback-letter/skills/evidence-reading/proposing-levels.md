# From the facts to the levels and the Bands

Read `facts/<login>.json` and `course.md` in the working folder. They are all this step reads: a fact missing from the file goes back to [gathering-facts.md](./gathering-facts.md) first.

## A valid proof

A fact is only a lead. It is a **valid proof** of a point when all three hold:

1. what it shows is what the point's `proof` asks for, read with its Banding Anchor when it has one;
2. it is credited to `student`;
3. it is dated at or before the Reading Day. Without a date, it is not shown to be in time.

`by the Reading Day` is a date in time. It may come from a Repository reading, a Copied reading or the link the Student gave, in the Evidence Project or outside it: the terms are the same. A link that does not open, or that you cannot read, is no valid proof. Neither is speech about a document the copy does not show: the reason says the document was not seen.

## The level

| The Student's own level | With a valid proof | Without one |
| --- | --- | --- |
| The top level | kept, `proven` | the level just below the top, `declared, not verified` |
| Between the lowest and the top | kept, `proven` | kept, `declared, not verified` |
| The lowest, or not rated | the lowest, `declared, not verified` | the same |

A level only stays or goes down by one. On a two-level Scale, the level below the top is the lowest. An empty Evidence Project changes nothing to this table: the levels declared still count.

## The reason

One or two sentences on what was declared and what was seen or not, where it was seen (for a Copied reading, the file, and the minute in a video or a sound): the level the Student gave when it was lowered, and which condition failed (no link, the link does not open, it could not be read, whose work it is, its date, or what it does not show); or that they did not rate the point. At the lowest level, rated or not, name the fact found for it if there is one.

The reason outlives this run and other readers use it. Word it from the facts and the point's `proof`. A Banding Anchor guides your reading and stays out of the record, quoted or paraphrased.

## The Band and the file

Apply [band-rule.md](../feedback-letter/band-rule.md) to each Competency's levels. Write the record in the shape [stored-evidence.md](./stored-evidence.md) gives, `standing` at `proposed` and `copied_readings` as in the facts, to `proposed/<login>.json`. When the rule gives no Band for a Competency, set its `provisional_band` to null and write to `held-back/<login>.json` instead.
