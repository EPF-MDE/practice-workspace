---
name: feedback-letter
description: "Draft and publish each Student's Feedback Letter, version 1: the hints sent before the Reading Day, with each Competency's Provisional Band. Use when the Instructor asks for the Feedback Letters, or for one Student's."
disable-model-invocation: true
---

The Instructor has asked for **Feedback Letters**, version 1: for each Student, one letter that replies to what they sent for each Competency, with hints to act on before the Reading Day. You run from the Instructor's own Course repository. The Course's material, its Students and its rules live there; this plugin holds none of them.

Version 1 names, for each Competency, the Student's **Provisional Band**: the Band their Self-assessment gives, as the letter corrects it, by the one Band rule in [band-rule.md](./band-rule.md). It names no Banding Anchor, no Locked answer and no Eval question. Versions 2 and 3, after the Reading Day and after the Eval, are not built yet: if the Instructor asks for one, say so and stop.

## 1. Gather what every letter shares

Do this once, before any letter.

1. **The Course's rules.** Find, in the Instructor's repository, the decision or document that sets the Course's rules for its Feedback Letter: the wording of an entry, its edge cases, and where a letter is published. If you cannot find it, ask the Instructor where it is. Those rules win over this skill on anything they settle, except on what a version 1 letter never names and on the Provisional Band: the level each point counts at, the Band rule and its wording in [letter-v1.md](./letter-v1.md). There this plugin wins. When the Course's rules disagree with it there, such as a rule that version 1 names no Band, tell the Instructor, and follow the plugin.
2. **The send date.** Ask the Instructor for it unless they gave it. Every letter reads each Store as it stood at the end of that day, in the Course's time zone (its Calendar, in the Course folder's settings), and leaves out any Send dated after it.
3. **The grid.** Read the repository's `publisher.json` and follow its `grid` to moodle-publisher's Grid Source. From it, take each Competency's points, in the Course's order: each point's id, statement and Band, Basic, Solid or Outstanding.
4. **The Course folder.** Its settings give the Scale, in order, whose last level is the top level, and the Calendar. Each Competency's Markdown file gives its points, each with its Band and its `proof`, as in `::: point {#C1.a band=Basic}`: where the grid gives no Band for a point or disagrees with the Course folder, the Course folder wins. It gives its Competency Checks too: their choice fields, the Correct option of each, marked `correct=`, and the point each checks, marked `point=`; and its drawings' check points, each with the point it shows, marked `point=` too.
5. **The Store.** The Instance's settings name its repository (`WORKSPACE_REPOSITORY`), its label (`WORKSPACE_STORE_LABEL`) and its Store App (`WORKSPACE_STORE_APP_SLUG`). Ask the Instructor for whichever you cannot find. Read it with `gh`, as [reading-the-store.md](./reading-the-store.md) says.
6. **The Band rule's reach.** For each Competency, check that it has exactly one Basic point, at least one Solid point and exactly one Outstanding point, and that every point's Band is found. Tell the Instructor, before drafting, each Competency that does not: its letters name no Provisional Band for it.
7. **The Students.** The Instructor names them, or says "every Student": then take the Roster, keyed by numeric GitHub id. Confirm the list with the Instructor before drafting.

## 2. Draft one letter per Student, in subagents

For each Student, start one subagent with the `feedback-letter:letter-drafter` agent, several at once. Give each, in its prompt:

- the Student's numeric GitHub id, the name the Course's rules address the letter to, and the Evidence Project the Roster names for them, if any;
- the send date and the Course's time zone;
- the grid's points for each Competency, each with its Band and its `proof`;
- the Competencies the Band rule does not apply to, from step 1.6;
- the Scale, in order, with its top level named;
- each Competency's Competency Checks: each field, its Correct option and its `point=`;
- each Competency's drawings' check points: each drawing, each check point's id and its `point=`;
- the Store's repository, label and Store App login;
- the Course's rules for the letter, quoted or by path;
- the path of [letter-v1.md](./letter-v1.md), the shape and entries it follows, and the path of [band-rule.md](./band-rule.md), the Band rule.

Each subagent reads only its own Student's issues in the Store and the links they gave as proof, drafts the letter and returns it. It publishes nothing.

## 3. Approve each letter in the chat

Show the Instructor one letter at a time, in full, each under the Student's id. Before showing it, read it against [letter-v1.md](./letter-v1.md)'s "Never in the letter": a letter that holds anything it lists goes back to its subagent, or you fix it, before the Instructor sees it. The Provisional Band is not on that list: a letter keeps it.

For each letter, the Instructor answers one of:

- **approve**: publish it as it stands;
- **edit**: they say what to change; change it, show it again and wait for their answer;
- **skip**: publish nothing for this Student and move on.

Never publish a letter the Instructor has not approved in this chat. Never batch the approvals: one answer is for one letter.

## 4. Publish each approved letter

Publish it where the Course's rules say, as soon as it is approved, before showing the next. Note what you published and where.

At the end, list for the Instructor each Student with what happened to their letter: published, with its link; skipped; or failed, with why. Sending the letters' links to the Students is the Instructor's.
