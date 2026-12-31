# Practice workspace

The engine a course runs so that each Student practises its Competencies on their own, one Path at a time, and then sits its Eval on the same kind of Path. This glossary holds the engine's language only. A course's own words stay in that course's glossary, which points here. The Eval's own words are in [EVAL_GLOSSARY.md](./EVAL_GLOSSARY.md), the Repository reading's in [READING_GLOSSARY.md](./READING_GLOSSARY.md), and the Software Factory's, which build the engine, in [FACTORY_GLOSSARY.md](./FACTORY_GLOSSARY.md): [GLOSSARY-MAP.md](./GLOSSARY-MAP.md) says which to open.

## Language

### The engine and its courses

**Practice workspace**: The space, signed into with GitHub, where each Student follows a Path per Competency on their own, for their Practice and then for their Eval. It is one public engine, and each course that uses it runs its own Instance with its own Course folder (ADR-0001). _Avoid_: platform, portal, app

**Engine**: This repository: the code of the Practice workspace, which holds no course. It knows a course only through the Course folder it is given at start. _Avoid_: core, framework

**Instance**: One course's running Practice workspace: a released version of the Engine, that course's Course folder, and its own apps, secrets and Store. _Avoid_: deployment, tenant

**Instance settings**: What an Instance is given in its environment rather than in its Course folder: its secrets, its GitHub Apps, its Store's repository, PostHog, its public URL, its tldraw licence key, its Proposals key and the Instructor's numeric GitHub id. They hold none of the Course's material.

**Course**: A taught course that runs an Instance. Its material and what it says of its Students stay in its own repository, never here. _Avoid_: class, module

**Course folder**: Everything a Course gives the Engine: its settings, its content (one Markdown file per Competency), its drawings and its images, under `images/`, which a Step shows. It may also describe its Eval, in `eval.toml`. The Engine reads it at start and refuses to start on one that is incomplete or inconsistent. _Avoid_: course config, content directory

**Demo course**: The fictional Course folder shipped with the Engine, for its own tests and its README. No real Course, Student or answer is in it.

### People

**Student**: Someone on a Course's Roster, who follows the Paths. _Avoid_: user, learner

**Instructor**: The person who writes a Course's material and reads what its Students send. They sign in with GitHub like a Student, recognised by the numeric GitHub id in the Instance settings, checked on every request; they need not be on the Roster. _Avoid_: teacher, admin

**Roster**: The list of a Course's Students, keyed by their numeric GitHub id, naming each Student's Group and, unless the Course folder's settings read nothing when a Student declares none, their Evidence Project. Sign-in is checked against it. _Avoid_: class list, whitelist

**Group**: The Students of a Course who receive the same Group-specific content, named once in the Course folder's settings. _Avoid_: class, cohort, team

**Group block**: The part of a Step only one Group's Students see, opened in the content by the block id the Course folder's settings give that Group. A Step with one Group's block has one for every Group. _Avoid_: variant

**Upstream repository**: The repository a Group's Students start their Evidence Project from, if the Course folder's settings name one. The Repository reading credits the code of its course branches to those branches, not to the Student. _Avoid_: template

**Fallback Branch**: One of an Upstream repository's course branches that a Student who fell behind can start from, each built on the one before, in the order the Course folder's settings list them. The Evidence panel names the one a fact is credited to. _Avoid_: rescue branch

### What a Student follows

**Competency**: One capability a Course assesses independently. Every Course has the same three, C1, C2 and C3, in that order: the Engine's fixed set, not a setting. The Course folder gives each its title and the minutes its Path is given, in its settings, and its content in one Markdown file. _Avoid_: skill, criterion, learning outcome

**Point**: One statement of what a Student can say or show for a Competency. The Course folder describes it once, for every reader: its id, its Band, its statement, its proof and its _to get there_ for each level of the Scale below the top. Every version of the Feedback Letter takes its points from the Course folder alone, in its order.

**Proof**: What proves a point, in one text of the Course folder that also says which forms give that proof, such as a pull request or a video that shows it, whatever the evidence comes in. A fact a Repository reading or a Copied reading finds is only a lead towards a Band: it counts once compared with the point's proof, which the `feedback-letter` plugin's `evidence-reading` skill does. Naming the forms is not built yet: today a proof is one optional sentence of its point, which the closing step quotes.

**Path**: The steps one Student follows through one Competency: material to read, fields to fill and Competency Checks, the Instructor's answer to a step showing only once the Student's own is stored. The Practice and the Eval follow the same kind of Path and differ only in how it ends. Every Path of the Practice has a closing step, never optional, and the Engine refuses a Competency without one: it designs nothing for a Path without it, such as a home page with no closing step to link to. The Eval has no closing step: it ends on an end screen. On a wide screen every part of a Path, its closing step included, has one width, split in two columns: the Student reads and acts on the left (a Step's text, its questions and answers, the Self-assessment's points, the Evidence Plan and Evidence Project forms, the buttons) and looks things up on the right (a Schema, code, the Repository reading, help on what to declare). A part with nothing to look up takes the whole width; on a narrow screen what is on the right comes under what it goes with. _Avoid_: journey, course, parcours

**Step**: One position on a Path, with what it gives the Student to read and what it asks them to send. _Avoid_: page, lesson

**Home page**: The page a Student signs in to. It lists the Course's Competencies, each with what the Student has sent in one line, and opens one at a time: the way to its Path, its Evidence panel, the Transfer sent and the Evidence Plan. _Avoid_: dashboard (that is the Instructor's, in EVAL_GLOSSARY.md), opening screen

**Transfer**: A Step where a Student plans what a Competency asks for on a project of their own. What they send there becomes the _to get there_ of the point it fills, in their Evidence Plan. _Avoid_: homework

**Schema**: A drawing of a system the Instructor made, shown to the Student beside a Step's text, in the right column a Path keeps for what the Student looks up, not as an image within the text. _Avoid_: diagram

**Locked answer**: The Instructor's answer to a Step, withheld by the server until the Student's own answer to that Step is stored: hiding it in the browser would still send it. A Step that waits for an earlier Step's answer is withheld the same way. _Avoid_: solution, hidden answer

**Competency Check**: A question with a few choices, set on the material a Student has just read, corrected and explained once they send it. It tells a Student whether they understood; it is not graded, and it is not their Self-assessment. _Avoid_: Check (a CI job is a "check", in lowercase), quiz, test, exercise

**Correct option**: The option of a Competency Check's choice field that the Instructor marks, with `correct=`. It is part of the Locked answer: once the Student has sent theirs, their options show it, and their own wrong option beside it. _Avoid_: right option, right answer

**Challenge**: An optional part of a Path, before its closing step, for a Student who finds the Path too easy. It holds a Redo and a Transfer. _Avoid_: bonus, extra

**Redo**: Choice fields on another case than the material's, taken with the material closed and corrected only once every one is answered. A Student who reopens the material may still answer, but their answers then count only towards understanding the material, and their record notes that they reopened it. _Avoid_: retry, retake

A Check's choice field may also name the point of the Competency it checks, with `point=`, such as `point=C1.b`; the content check refuses a point the Competency does not have, and `point=` on any field but a choice field.

**Practice**: A Student's Paths through a Course's Competencies before the Eval, each ending on their Self-assessment and Evidence Plan. It is not graded. _Avoid_: review, revision, training

**Eval**: The Path a Student follows at the end of a Course, where they answer the Instructor's questions on each Competency, one at a time, with concrete examples from their Evidence Project. It has no closing step: it ends on an end screen, which says their answers are stored. _Avoid_: exam, oral, test

### What a Student sends

**Send**: One thing a Student stores: an answer, a drawing, a Self-assessment, an Evidence Plan, a declaration or a question. A Send never rewrites an earlier one. _Avoid_: save, submission

**Self-assessment**: For one Student and each Competency, where they stand on each point its Path says they can explain, on the levels the Course folder sets. It is not graded, the Instructor sees it, and the Evidence Plan is drafted from it. _Avoid_: self-evaluation, quiz

**Scale**: The levels a Self-assessment rates each point on, in order, each with an id and a label, listed in the Course folder's settings. Its last is the **top level**, the one that says a point is done: a point rated at it needs a link to the work, and the Evidence Plan leaves it out. A content's _to get there_ is written for a level below the top. _Avoid_: grade, rubric

**Band**: How far a point of a Competency, or a Student in it, reaches. A point has one of three, set in the Course folder: Basic, Solid or Outstanding. A Student has one per Competency, of five: Resit/Not Evaluable, Needs Work, then the same three. It follows from their points' levels on the Scale, by one rule, the same for every Course; Not Evaluable is for a Student absent from the Eval with no point proven, or who handed in nothing at all. A Self-assessment rates no point on a Band. An Instance builds only the point's Band, not the Student's; the rule serves only to find the points at the edge of a Provisional Band, for the Validator, and the level a point's Band requires, for the Eval's Criterion. _Avoid_: tier, difficulty

**Banding Anchor**: What the Instructor compares a Student's evidence and answers with on one point, kept with that point in the Course folder, in the part of the point only the Instructor reads, which an Instance drops when it loads the folder: a model answer for each level of the Scale except the lowest, the near-misses, which show what is not enough, and the follow-up question to ask. It is the Instructor's only: no Student is ever served it, and no Feedback Letter quotes it. It sits in a `::: instructor` block inside the point's `::: point` block, in parts: `::: model-answer {level=<level>}` for each level, `::: near-misses`, `::: follow-up` and, optionally, `::: variant {group=<Group>}`, which adds to the common answer for one Group. These parts are known only inside an `::: instructor` block. `verify` names each point with none, each part one lacks and each variant for no Group, never its words, and still succeeds; an Instance starts with or without them. Only the Validator, an Instructor's command, reads it, through a way in of its own.

**Evidence Plan**: For one Student and each Competency, for each point of their Self-assessment not yet done, the evidence they will put in their Evidence Project before the Reading Day, and what to do to get there. The Practice workspace drafts it from their Self-assessment and the Student amends it until the Reading Day. When every point they rated is at the top level, it is empty, and they can confirm it so. _Avoid_: Practice Plan, roadmap

**Confirmation**: A Student's Send that confirms their Evidence Plan for one Competency, at its closing step, with the example they will show at the Eval. While one runs, the Instance knows it, in its memory and never in the Store: the page shows it running after a reload, and a second one for the same Student and Competency is refused until it ends. Once it ends, the page shows the confirmed Evidence Plan or, if it failed, why. _Avoid_: submission, validation

**Evidence Project**: What a Student gives to read as their evidence for one Competency, whatever its form or host: a GitHub or GitLab repository, or **another link**, such as a shared folder of videos, which the Practice workspace never opens. It is the one they declare for that Competency, else the one they declared for every Competency before each could have its own, else the one the Roster names for them; in a Course whose settings read nothing when a Student declares none, only one they declare. They may change it for each Competency until the Reading Day, and two Competencies may share one. _Avoid_: evidence folder, default repository, fork, portfolio, project

### What the Instructor sends

**Evidence reading**: The chain from a Student's evidence to its **record**, read by the Eval and their Feedback Letter, never the Student: the facts found, a Reading Day level for each point and a Provisional Band for each Competency, proposed or validated; or that there is nothing to read. The evidence is their Evidence Project and any link they give outside it: all of it is read, and it proves a point only when it shows what the point's proof asks for and can be tied to the Student. The record is kept in two places: its levels and Provisional Bands are one Store entry per Student, which the Instructor writes from their own machine with the Engine's command, and which a newer one supersedes as a whole, except that a proposed one never supersedes a validated one; its facts are in the Frozen readings and the Copied readings the entry points to. What is not a repository is read too, through its Copied reading, which the `feedback-letter` plugin's `copy-evidence` skill makes; its `evidence-reading` skill proposes the levels and records the Instructor's validation; an Instance reads the entry's Reading Day levels and whether it is validated, for the Eval's Dashboard, again each time a Group session opens; one on the GitHub Store also reads the facts the entry points to, to name to the Instructor each Student with no record or whose facts are lost, where one in memory reads a fake, or none. The `evidence-records` command writes it, one file per Student, for the question generator.

**Frozen reading**: A Repository reading as it stood when a Student's first Evidence reading record was written, copied once to a file of its own on the data branch and read at that commit, so no later batch or refresh changes it. A record that says there is nothing to read freezes none. It holds the commit of each branch and pull request it read. Every later record of that Student, a validation included, points to the same Frozen readings.

**Copied reading**: What was read, from a copy on the Instructor's machine, of a link the Repository reading does not read: the date of the copy, each file's path and hash, and the facts, each with its file, and its minute in a video or a sound. The copied files never leave the machine (ADR-0024). Each one posted is a file of its own that no later one writes over, and the latest copy of a link is its current one; an Evidence reading's record names the exact ones it rests on. No Student sees it. _Avoid_: copy (the files themselves), manual reading

**Reading Day level**: The Scale's level the Evidence reading proposes, and the Instructor validates, for a Student's point, with its reason: proven when above the lowest and backed by a fact credited to them and dated by the Reading Day, else declared and not verified. The top level needs their own proof, so it can be below their rating. It is kept in the Evidence reading's record, in the Store.

**Provisional Band**: A Student's Band on a Competency before the Eval confirms or moves it, proposed and validated like a Reading Day level. It follows, by the Band's one rule, from their Reading Day levels or, before the Reading Day, their Self-assessment as their Feedback Letter corrects it. Besides the Band's five, it can be "Solid, to be justified": Solid's line holds but the Basic point is at the lowest level, so a _justification_ question decides between Solid and Needs Work. It is kept in the Evidence reading's record, in the Store, which checks only that it is one of these six: the rule lives in the `feedback-letter` plugin, and the Validator applies it to find which points' levels, one step up or down, would change it.

**Feedback Letter**: An AI agent's report on each Student's evidence, one section per Competency, which carries the Instructor's judgement. It opens on a frame that says so, with the days the Instructor approved and reread it, then their judgement, in their own words, which no agent drafts and without which it is not published; the rest is the agent's. Version 1, before the Reading Day, names each Competency's Provisional Band, from their Self-assessment as the letter corrects it, and gives hints on their Evidence Plan. Version 2, between the Reading Day and the Eval, words their validated Evidence reading record: each Provisional Band and what it rests on. Version 3, after the Eval, gives each Competency's final Band from final levels the Instructor validates in the chat before it is drafted, and what each rests on: it may recall a question the Student was asked and quote their Eval answer, and words a Desk note without quoting it. The final levels are kept nowhere but in the letter. No version names a Banding Anchor or Locked answer, nor quotes or paraphrases a Proposal; only version 3 recalls an Eval question. The Engine's `feedback-letter` plugin, not an Instance, drafts it from the Student's Store in the Instructor's Course repository. Once the Instructor has approved it, let it rest a night and reread it, it is shared by secret gist, one per Student, each version a revision at the same link, and marked on the Student's issue in the Store by a comment with the version, the date and the link, which is not a Send. _Avoid_: feedback, review; report names only the agent's part of it

### Time

**Calendar**: A Course's Close and Reading Day, and the time zone it shows them in, set in the Course folder's settings. Each Course keeps its own.

**Close**: The instant a Course's Practice stops taking new answers, set in the Course folder's settings, in the Course's time zone. After it and until the Reading Day, a Self-assessment level only moves up to the top level of the Course's Scale, with a link to the work, so the Self-assessment cannot be rewritten to look better than the Practice was; the Evidence Plan and Evidence Project stay editable. _Avoid_: deadline, cut-off

**Reading Day**: The instant from which the Instructor reads each Student's Evidence Project, set in the Course folder's settings, in the Course's time zone, and never before the Close. Nothing sent after it is read. _Avoid_: deadline, freeze

### Where it is kept

**Store**: Where every Send is kept, with every version, as dated entries: a Student's current state is the latest entry of each kind. It speaks the domain, never its backend, and checks no rule: its callers decide what may be sent, and when; an Instance sets which repository, label and data branch hold it. _Avoid_: database, persistence, storage
