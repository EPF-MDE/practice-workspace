---
name: feedback-letter
description: "Draft and publish each Student's Feedback Letter: version 1, the hints sent before the Reading Day, or version 2, the Provisional Bands and what they rest on, sent before the Eval. Use when the Instructor asks for the Feedback Letters, or for one Student's."
disable-model-invocation: true
---

The Instructor has asked for **Feedback Letters**: one per Student, for the whole Roster or the Students named, each approved in the chat before it is published. You run from the Instructor's own Course repository. The Course's material, its Students and its rules live there; this plugin holds none of them.

Two versions exist. When the Instructor does not say which, ask, and wait for the answer:

- **Version 1**, before the Reading Day: it replies to what a Student sent, with hints to act on, and names the **Provisional Band** their Self-assessment gives as the letter corrects it. Its shape is [letter-v1.md](./letter-v1.md).
- **Version 2**, after the Reading Day and before the Eval: it words the Student's **validated** Evidence reading record, its Provisional Bands and what they rest on. Its shape is [letter-v2.md](./letter-v2.md).

Version 3, after the Eval, is not built yet: if the Instructor asks for it, say so and stop.

## 1. Gather what every letter shares

Do this once, before any letter.

1. **The Course's rules.** Find, in the Instructor's repository, the decision or document that sets the Course's rules for its Feedback Letter: its opening and closing, the wording of an entry, its edge cases. If you cannot find it, ask the Instructor where it is. Those rules win over this skill on the wording. This plugin wins on where a letter is published, on what [never-in-a-letter.md](./never-in-a-letter.md) lists, and on the Provisional Band: its wording, and the level each point counts at. When the Course's rules disagree there, such as a rule that version 1 names no Band or that a letter goes somewhere else, tell the Instructor, and follow the plugin.
2. **The date.** Version 1: the send date, which you ask for unless the Instructor gave it; every letter reads each Store as it stood at the end of that day, in the Course's time zone (its Calendar, in the Course folder's settings). Version 2: the Reading Day's instant, from the same Calendar.
3. **The grid.** Read the repository's `publisher.json` and follow its `grid` to moodle-publisher's Grid Source. From it, take each Competency's points, in the Course's order: each point's id, statement and Band, Basic, Solid or Outstanding.
4. **The Course folder.** Its settings give the Scale, in order, whose last level is the top level, and the Calendar. Each Competency's Markdown file gives its points, each with its Band and its `proof`, as in `::: point {#C1.a band=Basic reading=declared-link}`: where the grid gives no Band or no statement for a point, or disagrees with the Course folder, the Course folder wins.
5. **For version 1 only**, from the same files: the Competency Checks, with their choice fields, the Correct option of each, marked `correct=`, and the point each checks, marked `point=`; the drawings' check points, each with the point it shows, marked `point=` too; and the Competencies [band-rule.md](./band-rule.md)'s "When it applies" leaves out, which you tell the Instructor before drafting, since their letters name no Provisional Band for them.
6. **For version 2 only**, where each point's Banding Anchor is: in the Course folder or elsewhere in the repository.
7. **The Store.** The Instance's settings name its repository (`WORKSPACE_REPOSITORY`), its label (`WORKSPACE_STORE_LABEL`) and its Store App (`WORKSPACE_STORE_APP_SLUG`). Ask the Instructor for whichever you cannot find. Read it with `gh`, as [reading-the-store.md](./reading-the-store.md) says.
8. **The Students.** The Instructor names them, or says "every Student": then take the Roster, keyed by numeric GitHub id. Confirm the list with the Instructor. Every Student on it ends in the report.
9. **The working folder**, new for this run and outside every repository. It holds Students' personal data: give the Instructor its path, to delete once the letters are sent.

## 2. Sort the Students

1. **Version 2 only: whose record gives a letter.** Read each Student's latest record, as [reading-the-store.md](./reading-the-store.md) says. Only a `validated` one gives a letter, one that says there was nothing to read included. For a latest record still `proposed`, or no record at all, there is **no letter**: note the Student and that reason for the report.
2. **Each Student's gist.** For those who get a letter, do [publishing.md](./publishing.md)'s "Before drafting".

Tell the Instructor who gets a letter and who does not, with why. Draft a Student's letter only once their questions from "Before drafting" are answered; the others need not wait.

## 3. Draft one letter per Student, in subagents

For each Student who gets a letter, start one subagent with the `feedback-letter:letter-drafter` agent, several at once. Give each, in its prompt:

- **the version**, and the absolute path of this skill's folder, whose files it follows;
- the Student's numeric GitHub id, and the name the Course's rules address the letter to;
- the date from step 1.2, with the Course's time zone;
- each Competency's points, in the grid's order, each with its statement, its Band and its `proof`;
- the Scale, in order, with its top level named;
- the Store's repository, label and Store App login;
- the Course's rules for the letter, quoted or by path;
- for version 1: the Evidence Project the Roster names for them, if any; the Competencies the Band rule does not apply to; each Competency Check's fields, with their Correct option and `point=`; and each drawing's check points, with their id and `point=`;
- for version 2: the path of the Banding Anchors.

Each subagent reads only its own Student's part of the Store and, for version 1, the links they gave as proof. It returns the letter and a note for you, and publishes nothing.

## 4. Approve each letter in the chat

Before showing a letter, check it: it holds nothing that [never-in-a-letter.md](./never-in-a-letter.md) lists and, for version 2, its Bands and levels are the record's, one by one. A letter that fails goes back to its subagent, or you fix it, before the Instructor sees it.

Then show the Instructor one letter at a time, in full, each under the Student's id, with its subagent's note and what approving it will do: create their gist, or revise it, and mark it on their issue. For each letter, the Instructor answers one of:

- **approve**: publish it as it stands, and mark it;
- **edit**: they say what to change; change it, show it again and wait for their answer. In version 2, a level or a Band is corrected in the record, with `/feedback-letter:evidence-reading validate`, and the letter drafted again from it;
- **skip**: publish nothing for this Student and move on.

One answer is for one letter, the one just shown: never publish a letter the Instructor has not approved in this chat, and never batch the approvals.

As soon as a letter is approved, publish and mark it as [publishing.md](./publishing.md)'s "Once a letter is approved" says, before showing the next.

## 5. Report

Done when every Student of the list has exactly one line, under one of:

- **published**, with the version and the gist's link;
- **published but not marked**, with the link and why: the Instructor keeps it, as the next version will ask for it;
- **skipped**: in step 4, or before drafting, when the Instructor did not want a version already sent written again;
- **no letter**, with the reason: the record is only proposed, there is no record, or what failed.

Name too each link the Instructor gave that you marked. Sending the links to the Students is the Instructor's.
