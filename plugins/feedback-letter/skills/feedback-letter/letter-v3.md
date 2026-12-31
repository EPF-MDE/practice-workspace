# The Feedback Letter, version 3

Version 3 is sent after the Eval. It tells a Student their final **Band** for each Competency, the points that give it, and what each point's final level rests on, with one next step per Competency.

Its levels are **final levels the Instructor validated in the chat**, Student by Student, before the letter was drafted (the skill's step 3). The letter **words them**, and judges nothing again: every level and Band in it is the validated one, even where you would have decided otherwise. One that looks wrong goes in your note to the Instructor, and the letter still follows it. The final levels are kept nowhere but in the letter.

It opens on the frame and the empty judgement, and speaks in the report's voice, as [frame-and-judgement.md](./frame-and-judgement.md) says: this is step 3. The Course's rules for version 3 win over this file on the rest of the opening, the closing and the wording of an entry. With none for version 3, the frame is the whole opening, and the letter closes on one sentence that says these Bands are final.

## The final levels

What the skill proposes to the Instructor, point by point, and what they validate or correct:

- **A point with no question at the Eval keeps its Reading Day level**, the validated record's.
- **A point with a question** starts from its Reading Day level, and the Eval confirms or moves it. What it rests on, in this order: the question asked; the Student's Eval answer, and their answer to its Follow-up; what a Desk note on that answer settled; then AI's Proposal on it. Say where these disagree. A Proposal only informs the Instructor: it is never a decision.
- **Work done after the Reading Day** can support an answer, but is not worth the top level: a level that rests on it is at the last level but one at most.
- **"Solid, to be justified" is settled**: when the Instructor accepts the Student's justification of the Basic point, the Band is Solid, even where Outstanding's line holds, as [band-rule.md](./band-rule.md)'s exception says; otherwise it is Needs Work. Version 3 never names "Solid, to be justified" as a Band.
- **A Student absent from the Eval**, with no Eval answer: only proofs count, the points whose verification in the record is `proven`, and the Band is Basic at most: at least one proven point gives **Basic**, none gives **Not Evaluable**.
- **A Student with no validated record** is named to the Instructor, who says what to do: never guess.

The Band of each Competency follows from the final levels by [band-rule.md](./band-rule.md), but for an absent Student, as above. For a Student who sat the Eval, no point above the lowest level gives **Resit**.

## Its shape

```markdown
<the frame and the empty judgement, as frame-and-judgement.md gives them>

<the rest of the opening, addressed to the Student>

## C1: <the Competency's title>

**Band: <Band>**, from <the points that give it>.

### <point id>: <the point's statement, from the Course folder>

<the entry>

### <next point id>: …

**Next step:** <one thing to do next>

## C2: <the Competency's title>

…

<the closing>
```

One section per Competency, in the Course folder's order, and one entry for **every** point it has, in the Course folder's order.

## The Band line

The final Band, then the points that give it. To name them, read that Band's line in [band-rule.md](./band-rule.md) and take the points it speaks of that meet it, at the final levels: for Solid, the Solid points; for Needs Work, those above the lowest level. For an absent Student, name the proven points that give Basic, or say that none was proven. The frame says the Bands are final: do not say here that the Eval will confirm or move it.

## An entry

Write to the Student, as "you", in the report's voice, in a few sentences, in this order:

1. **The final level**, by its label on the Scale, and whether the Eval **confirmed** the Reading Day level or **moved** it, up or down, naming the Reading Day level when it moved. A point with no question at the Eval: say its level is the Reading Day's.
2. **What it rests on.** For a point with a question: recall the question asked, and quote the Student's own answer, the passage that bears on the point, word for word, as theirs, with the link they gave, if any. Quote the passage itself, not only a link: the Store's repository is deleted after the verdict. For a point with no question: what the Reading Day read, from the record's facts and reason, as version 2 gives it. Say it when the answer rests on work done after the Reading Day, and that this is why the level is not the top one.
3. **What a Desk note settled**, when there is one: what it settled, reworded for the Student, never quoted.

The reasons are the agent's wording of what the validated levels rest on, the sources above. A Proposal's content, its level, its quote or its summary of the Student, never appears, even paraphrased.

## The next step

Each Competency ends on **one next step**: one concrete thing for the Student to do with this Competency from here, built on the point furthest from the top level, its `proof` and its _to get there_ in the Course folder. One step, not a list.

## Nothing to read

A validated record with `nothing_to_read` holds no Reading Day level. Name the Student to the Instructor before proposing any level, as for a Student with no validated record, and do what they say: never guess. For a Student also absent from the Eval, every Competency is Not Evaluable: the letter is the frame and the empty judgement, the rest of the opening, one short paragraph that says so, and the closing.
