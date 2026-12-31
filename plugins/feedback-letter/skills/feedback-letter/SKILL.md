---
name: feedback-letter
description: "Draft and publish each Student's Feedback Letter: version 1, the hints sent before the Reading Day; version 2, the Provisional Bands and what they rest on, sent before the Eval; or version 3, the final Bands, sent after the Eval once the Instructor has validated each point's final level. Use when the Instructor asks for the Feedback Letters, or for one Student's."
disable-model-invocation: true
---

The Instructor has asked for **Feedback Letters**: one per Student, for the whole Roster or the Students named, each an agent's report on the Student's project that carries the Instructor's own judgement, as [frame-and-judgement.md](./frame-and-judgement.md) says. Each is approved in the chat, left to **rest** a night, then reread by the Instructor before it is published. When they come back to letters already resting, go straight to step 6. You run from the Instructor's own Course repository. The Course's material, its Students and its rules live there; this plugin holds none of them.

Three versions exist. When the Instructor does not say which, ask, and wait for the answer:

- **Version 1**, before the Reading Day: it replies to what a Student sent, with hints to act on, and names the **Provisional Band** their Self-assessment gives as the letter corrects it. Its shape is [letter-v1.md](./letter-v1.md).
- **Version 2**, after the Reading Day and before the Eval: it words the Student's **validated** Evidence reading record, its Provisional Bands and what they rest on. Its shape is [letter-v2.md](./letter-v2.md).

- **Version 3**, after the Eval: it gives each Competency's final **Band**, from final levels the Instructor validates in this chat, Student by Student, before any of their letter is drafted. Its shape and its rules for the levels are [letter-v3.md](./letter-v3.md).

## 1. Gather what every letter shares

Do this once, before any letter.

1. **The Course's rules.** Find, in the Instructor's repository, the decision or document that sets the Course's rules for its Feedback Letter: its opening and closing, the wording of an entry, its edge cases. If you cannot find it, ask the Instructor where it is. Those rules win over this skill on the wording. This plugin wins on where a letter is published, on what [never-in-a-letter.md](./never-in-a-letter.md) lists, on [frame-and-judgement.md](./frame-and-judgement.md)'s frame, two voices and judgement, and on the Provisional Band: its wording, and the level each point counts at. When the Course's rules disagree there, such as a rule that version 1 names no Band, that a letter goes somewhere else, or that the Instructor speaks in its opening or closing, tell the Instructor, and follow the plugin.
2. **The Instructor's name**, as the Course's rules sign or address the letter, for the frame and the judgement's heading. Ask for it when they give none.
3. **The date.** Version 1: the send date, which you ask for unless the Instructor gave it; every letter reads each Store as it stood at the end of that day, in the Course's time zone (its Calendar, in the Course folder's settings). Version 2: the Reading Day's instant, from the same Calendar. Version 3: no cut-off; the Reading Day's instant still tells which work dates from after it.
4. **The Course folder**, the only source of the points. Its settings give the Scale, in order, whose last level is the top level, and the Calendar. Each Competency's Markdown file gives its points, in the Course folder's order, each with its id, its statement, its Band, Basic, Solid or Outstanding, and its `proof`, as in `::: point {#C1.a band=Basic reading=declared-link}`.
5. **For version 2 only**, where each point's Banding Anchor is: in the Course folder or elsewhere in the repository.
6. **For version 1 only**, from the same files: the Competency Checks, with their choice fields, the Correct option of each, marked `correct=`, and the point each checks, marked `point=`; the drawings' check points, each with the point it shows, marked `point=` too; and the Competencies [band-rule.md](./band-rule.md)'s "When it applies" leaves out, which you tell the Instructor before drafting, since their letters name no Provisional Band for them.
7. **For version 3 only**, the Competencies [band-rule.md](./band-rule.md)'s "When it applies" leaves out, which you tell the Instructor before validating: they set those Bands themselves in step 3.
8. **The Store.** The Instance's settings name its repository (`WORKSPACE_REPOSITORY`), its label (`WORKSPACE_STORE_LABEL`) and its Store App (`WORKSPACE_STORE_APP_SLUG`). Ask the Instructor for whichever you cannot find. Read it with `gh`, as [reading-the-store.md](./reading-the-store.md) says.
9. **The Students.** The Instructor names them, or says "every Student": then take the Roster, keyed by numeric GitHub id. Confirm the list with the Instructor. Every Student on it ends in the summary.
10. **The working folder**, new for this run, outside every repository and outside the system's temporary folders, since the letters rest there overnight. It holds Students' personal data: give the Instructor its path, to delete once the letters are sent.

## 2. Sort the Students

1. **Versions 2 and 3: whose record gives a letter.** Read each Student's latest record, as [reading-the-store.md](./reading-the-store.md) says. Only a `validated` one gives a letter, one that says there was nothing to read included. In version 2, for a latest record still `proposed`, or no record at all, there is **no letter**: note the Student and that reason for the summary. In version 3, name each such Student to the Instructor, and ask what to do for them: do not guess. Do what they say, or note **no letter** and their reason.
2. **Each Student's gist.** For those who get a letter, do [publishing.md](./publishing.md)'s "Before drafting".

Tell the Instructor who gets a letter and who does not, with why. Draft a Student's letter only once their questions from "Before drafting" are answered; the others need not wait.

## 3. Version 3 only: the Instructor validates the final levels

A step of its own, before any version 3 letter is drafted, and separate from the approval of the letter in step 5. Do it here, in the chat, one Student at a time:

1. **Read** the Student's part of the Store, as [reading-the-store.md](./reading-the-store.md)'s "What a version 3 letter reads" says: their validated record and the facts it names, the Question set they sat, their Eval answers, the Proposals on them and the Desk notes.
2. **Propose** a final level for each point, by [letter-v3.md](./letter-v3.md)'s "The final levels", each with what it rests on: the Reading Day level, the question asked, the Student's answer, the Desk note, then AI's Proposal, in that order. Show the Student's answer before the Proposal, and say where these sources disagree. Then the Band those levels give each Competency, by [band-rule.md](./band-rule.md), with the points that give it.
3. **The Instructor validates or corrects** each level. A Band follows from the levels: change it only by changing a level, except for a Competency the Band rule leaves out, whose Band the Instructor sets. Show the final levels and Bands again, and wait for the Instructor to validate them as a whole.

A Proposal is never a decision: it only informs the Instructor, and a level they have not validated is no level. No letter is drafted for a Student until their levels are validated in this chat. The validated levels are kept nowhere but in the letter: hold them for step 4, and write them to no Store.

## 4. Draft one letter per Student, in subagents

For each Student who gets a letter, start one subagent with the `feedback-letter:letter-drafter` agent, several at once. Give each, in its prompt:

- **the version**, and the absolute path of this skill's folder, whose files it follows;
- the Student's numeric GitHub id, and the name the Course's rules address the letter to;
- the Instructor's name from step 1.2;
- the date from step 1.3, with the Course's time zone;
- each Competency's points, in the Course folder's order, each with its statement, its Band and its `proof`;
- the Scale, in order, with its top level named;
- the Store's repository, label and Store App login;
- the Course's rules for the letter, quoted or by path;
- for version 1: the Evidence Project the Roster names for them, if any; the Competencies the Band rule does not apply to; each Competency Check's fields, with their Correct option and `point=`; and each drawing's check points, with their id and `point=`;
- for version 2: the path of the Banding Anchors;
- for version 3: the Student's validated final levels and Bands from step 3, each level with whether it confirms or moves the Reading Day level and what it rests on, leaving out AI's Proposals, and whether they sat the Eval.

Each subagent reads only its own Student's part of the Store and, for version 1, the links they gave as proof. In version 3, it words the validated levels and judges nothing again. It leaves the judgement empty and the frame's dates as placeholders. It returns the letter and a note for you, and publishes nothing.

## 5. Approve each letter in the chat

Before showing a letter, check it: it opens on [frame-and-judgement.md](./frame-and-judgement.md)'s frame, for its version, with its two date placeholders; its judgement is empty; no "I" speaks outside a quote; it holds nothing that [never-in-a-letter.md](./never-in-a-letter.md) lists; and, for version 2, its Bands and levels are the record's, one by one; for version 3, the ones validated in step 3. A letter that fails goes back to its subagent, or you fix it, before the Instructor sees it.

Then show the Instructor one letter at a time, in full, each under the Student's id, with its subagent's note. For each letter, the Instructor answers one of:

- **approve**: the letter rests as it stands, and nothing is published yet;
- **edit**: they say what to change; change it, show it again and wait for their answer. In version 2, a level or a Band is corrected in the record, with `/feedback-letter:evidence-reading validate`, and the letter drafted again from it. In version 3, a level or a Band is corrected as in step 3, and the letter drafted again from the new levels;
- **skip**: publish nothing for this Student and move on.

One answer is for one letter, the one just shown: never batch the approvals.

As soon as a letter is approved, and before showing the next, write two files in a folder of the Student's own in the working folder: the letter, and nothing else, in `feedback-letter.md`; and in `resting.md`, the Student's id, the version, the date of the approval in the Course's time zone, the link of their gist or "no gist yet", and the Store's repository with the number of the issue to mark. Then the letter is **resting**.

Once every letter is shown, sum up as step 7 says and stop. The Instructor comes back when they choose: send no reminder.

## 6. After a night, reread and publish

The letter rests before it is published, not after: a Student who already has their gist's link sees a new version as soon as it is there.

When the Instructor comes back, find the working folder, asking for its path if this chat does not have it, and take each letter that has a `resting.md`. If this chat has not done step 1, do it first, but for the Students and the working folder, which the resting letters give: the frame needs the Instructor's name, the dates the Course's time zone, and a check the Course's rules. If a letter was approved the same day, say once that it has not had its night, then do as they decide. A letter with no frame and no judgement section rests in the old form: bring it to the new one first, as [frame-and-judgement.md](./frame-and-judgement.md)'s "A letter in the old form" says.

Show one letter at a time, in full, with one question: does anything bother you? Say what a no will do: ask for their judgement, then create their gist, or revise it, and mark it on their issue. Keep your own opinion of the letter for when they ask.

- **Something bothers them**: change that, looking first for what can go, check it as step 5 does, write it to `feedback-letter.md`, show it and ask again. A level or a Band is corrected as in step 5. In version 3, the levels the letter words are the validated ones, since they are kept nowhere else: a corrected level is validated as in step 3 before the letter is drafted again. The letter has had its night and does not rest again.
- **Nothing bothers them**: ask for **their judgement** of this Student's work, in their own words, one to three sentences; suggest no text. Check it as [frame-and-judgement.md](./frame-and-judgement.md)'s "The judgement" says, then put it under the judgement's heading word for word, and fill in the frame's dates: the approval's from `resting.md`, and today's, in the Course's time zone, even when both are the same day. Write it to `feedback-letter.md`, show the frame and the judgement as the Student will read them, then publish and mark it as [publishing.md](./publishing.md)'s "Once a letter has rested" says, delete its `resting.md`, marked or not, and show the next. A letter published but not marked keeps its link in the summary alone.
- **No judgement**: they give none, or not yet. Publish nothing: the letter goes on resting, its judgement still empty.
- **Skip**: publish nothing, and ask whether the letter goes on resting or is dropped. For a dropped one, delete its `resting.md`.

Never publish a letter the Instructor has not reread in this step, nor one whose judgement is empty, and never take one answer for several letters.

## 7. Sum up

Done when every Student of the list, or, in a run that starts at step 6, every Student with a resting letter, has exactly one line, under one of:

- **resting**, with the version and the path of the working folder, which the Instructor keeps until the letter is published: an approved letter, one skipped in step 6 that goes on resting, or one with no judgement yet;
- **published**, with the version and the gist's link;
- **published but not marked**, with the link and why: the Instructor keeps it, as the next version will ask for it;
- **skipped**: in step 5, dropped in step 6, or before drafting, when the Instructor did not want a version already sent written again;
- **no letter**, with the reason: the record is only proposed, there is no record, the Instructor said so, or what failed.

Name too each link the Instructor gave that you marked. Sending the links to the Students is the Instructor's.
