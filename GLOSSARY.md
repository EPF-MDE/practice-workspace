# Practice workspace

The engine a course runs so that each Student practises its Competencies on their own, one Path at a time, and then sits its Eval on the same kind of Path. This glossary holds the engine's language only. A course's own words stay in that course's glossary, which points here. The Software Factory's words, which build the engine, are in [FACTORY_GLOSSARY.md](./FACTORY_GLOSSARY.md).

## Language

### The engine and its courses

**Practice workspace**: The space, signed into with GitHub, where each Student follows a Path per Competency on their own, for their Practice and then for their Eval. It is one public engine, and each course that uses it runs its own Instance with its own Course folder (ADR-0001). _Avoid_: platform, portal, app

**Engine**: This repository: the code of the Practice workspace, which holds no course. It knows a course only through the Course folder it is given at start. _Avoid_: core, framework

**Instance**: One course's running Practice workspace: a released version of the Engine, that course's Course folder, and its own apps, secrets and Store. _Avoid_: deployment, tenant

**Instance settings**: What an Instance is given in its environment rather than in its Course folder: its secrets, its GitHub Apps, its Store's repository, PostHog, its public URL, its tldraw licence key and the Instructor's numeric GitHub id. They hold none of the Course's material.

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

**Fallback Branch**: One of an Upstream repository's course branches that a Student who fell behind can start from, each built on the one before. The Evidence panel names the one a fact is credited to. _Avoid_: rescue branch

### What a Student follows

**Competency**: One capability a Course assesses independently. Every Course has the same three, C1, C2 and C3, in that order: the Engine's fixed set, not a setting. The Course folder gives each its title and the minutes its Path is given, in its settings, and its content in one Markdown file. _Avoid_: skill, criterion, learning outcome

**Point**: One statement of what a Student can say or show for a Competency. The Course folder describes it once, for every reader: its id, its Band, its statement, its proof and its _to get there_ for each level of the Scale below the top. The Feedback Letter still takes its points from the grid in the Instructor's own Course repository; where the two disagree, the Course folder's points win.

**Proof**: What proves a point, in one text of the Course folder that also says which forms give that proof, such as a pull request or a video that shows it, whatever the evidence comes in. A fact the Repository reading finds is only a lead towards a Band: it counts once compared with the point's proof. Naming the forms, and comparing a fact with a proof, are not built yet: today a proof is one optional sentence of its point, which the closing step quotes.

**Path**: The steps one Student follows through one Competency: material to read, fields to fill and Competency Checks, the Instructor's answer to a step showing only once the Student's own is stored. The Practice and the Eval follow the same kind of Path and differ only in how it ends. Every Path has a closing step, never optional: the Engine designs nothing for a Path without one, such as a home page with no closing step to link to. On a wide screen every part of a Path, its closing step included, has one width, split in two columns: the Student reads and acts on the left (a Step's text, its questions and answers, the Self-assessment's points, the Evidence Plan and Evidence Project forms, the buttons) and looks things up on the right (a Schema, code, the Repository reading, help on what to declare). A part with nothing to look up takes the whole width; on a narrow screen what is on the right comes under what it goes with. _Avoid_: journey, course, parcours

**Step**: One position on a Path, with what it gives the Student to read and what it asks them to send. _Avoid_: page, lesson

**Home page**: The page a Student signs in to. It lists the Course's Competencies, each with what the Student has sent in one line, and opens one at a time: the way to its Path, its Evidence panel, the Transfer sent and the Evidence Plan. _Avoid_: dashboard, opening screen

**Transfer**: A Step where a Student plans what a Competency asks for on a project of their own. What they send there becomes the _to get there_ of the point it fills, in their Evidence Plan. _Avoid_: homework

**Schema**: A drawing of a system the Instructor made, shown to the Student beside a Step's text, in the right column a Path keeps for what the Student looks up, not as an image within the text. _Avoid_: diagram

**Locked answer**: The Instructor's answer to a Step, withheld by the server until the Student's own answer to that Step is stored: hiding it in the browser would still send it. A Step that waits for an earlier Step's answer is withheld the same way. _Avoid_: solution, hidden answer

**Competency Check**: A question with a few choices, set on the material a Student has just read, corrected and explained once they send it. It tells a Student whether they understood; it is not graded, and it is not their Self-assessment. _Avoid_: Check (a CI job is a "check", in lowercase), quiz, test, exercise

**Correct option**: The option of a Competency Check's choice field that the Instructor marks, with `correct=`. It is part of the Locked answer: once the Student has sent theirs, their options show it, and their own wrong option beside it. _Avoid_: right option, right answer

**Challenge**: An optional part of a Path, before its closing step, for a Student who finds the Path too easy. It holds a Redo and a Transfer. _Avoid_: bonus, extra

**Redo**: Choice fields on another case than the material's, taken with the material closed and corrected only once every one is answered. A Student who reopens the material may still answer, but their answers then count only towards understanding the material, and their record notes that they reopened it. _Avoid_: retry, retake

A Check's choice field may also name the point of the Competency it checks, with `point=`, such as `point=C1.b`; the content check refuses a point the Competency does not have, and `point=` on any field but a choice field.

**Practice**: A Student's Paths through a Course's Competencies before the Eval, each ending on their Self-assessment and Evidence Plan. It is not graded. _Avoid_: review, revision, training

**Eval**: The Path a Student follows at the end of a Course, where they answer the Instructor's questions on each Competency, one at a time, with concrete examples from their Evidence Project. _Avoid_: exam, oral, test

**Common question**: A Competency's first question, the same word for word for every Student of a Group, given by the Course folder.

**Changed constraint**: The Group's last, optional question, for Students aiming at the top Band of the Competency the Course folder names. Taking it never counts against a Student.

**Group session**: The time one Group takes the Eval in, which the Instructor opens, pauses, resumes and closes: _not open_, then _open_ and _paused_ in turn, then _closed_. The Course folder gives when it opens, in the Course's time. The Instance holds it in its memory, never in the Store, and every Student request of the Eval is refused unless their Group's is open. _Avoid_: exam session, sitting

**Question type**: What an Eval question asks for, one of six: _show_, _apply to the Evidence Project_, _on the course material_, _common_ (a Common question), _justification_ and _changed constraint_ (the Changed constraint). The Course folder maps only the first three, one to each level of the Scale. A _justification_ question comes last in a Competency whose Provisional Band is "Solid, to be justified", and asks the Student to justify the Basic point: with the justification the Band is Solid, without it Needs Work. Its Proposal says "yes" or "not yet".

**Question set**: One Student's generated questions for the Eval, for every Competency, kept as one Store entry. Each question holds its point, type, wording, the course-material section it cites, its expectation per level of the Scale and its follow-up, written ahead. A newer set supersedes the older one as a whole, never mixed with it, and is made only before the Group's Eval. Nothing generates or serves one yet. _Avoid_: exam paper, quiz

**Eval answer**: A Student's answer to one question of their Question set or its follow-up, kept as one Store entry: its text, an optional link or "I don't know", its Defocus, when the question was shown and the answer sent, and the version of the Question set it answers. It is never reopened. Only the Store's entry is built yet. _Avoid_: submission

**Defocus**: A time a Student spends outside the Eval's window during a question, with the reason they declare, kept with the Eval answer it interrupted. It never lowers a Band by itself.

### What a Student sends

**Send**: One thing a Student stores: an answer, a drawing, a Self-assessment, an Evidence Plan, a declaration or a question. A Send never rewrites an earlier one. _Avoid_: save, submission

**Self-assessment**: For one Student and each Competency, where they stand on each point its Path says they can explain, on the levels the Course folder sets. It is not graded, the Instructor sees it, and the Evidence Plan is drafted from it. _Avoid_: self-evaluation, quiz

**Scale**: The levels a Self-assessment rates each point on, in order, each with an id and a label, listed in the Course folder's settings. Its last is the **top level**, the one that says a point is done: a point rated at it needs a link to the work, and the Evidence Plan leaves it out. A content's _to get there_ is written for a level below the top. _Avoid_: grade, rubric

**Band**: How far a point of a Competency, or a Student in it, reaches. A point has one of three, set in the Course folder: Basic, Solid or Outstanding. A Student has one per Competency, of five: Resit/Not Evaluable, Needs Work, then the same three. It follows from their points' levels on the Scale, by one rule, the same for every Course; Not Evaluable is for a Student absent from the Eval with no point proven, or who handed in nothing at all. A Self-assessment rates no point on a Band. Only the point's Band is built yet, not the Student's. _Avoid_: tier, difficulty

**Banding Anchor**: What the Instructor compares a Student's evidence and answers with on one point, kept with that point in the Course folder, in the part of the point only the Instructor reads, which an Instance drops when it loads the folder: a model answer for each level of the Scale except the lowest, the near-misses, which show what is not enough, and the follow-up question to ask. It is the Instructor's only: no Student is ever served it, and no Feedback Letter quotes it. It is not built yet: nothing reads one.

**Evidence Plan**: For one Student and each Competency, for each point of their Self-assessment not yet done, the evidence they will put in their Evidence Project before the Reading Day, and what to do to get there. The Practice workspace drafts it from their Self-assessment and the Student amends it until the Reading Day. When every point they rated is at the top level, it is empty, and they can confirm it so. _Avoid_: Practice Plan, roadmap

**Confirmation**: A Student's Send that confirms their Evidence Plan for one Competency, at its closing step, with the example they will show at the Eval. While one runs, the Instance knows it, in its memory and never in the Store: the page shows it running after a reload, and a second one for the same Student and Competency is refused until it ends. Once it ends, the page shows the confirmed Evidence Plan or, if it failed, why. _Avoid_: submission, validation

**Evidence Project**: The repository a Student puts their evidence for one Competency in: the one they declare for that Competency, else the one they declared for every Competency before each could have its own, else the one the Roster names for them; in a Course whose settings read nothing when a Student declares none, only one they declare. They may change it for each Competency until the Reading Day, and two Competencies may share one. _Avoid_: default repository, fork, portfolio, project

**Repository reading**: What the Practice workspace reads of a Student's Evidence Project, to show the Student and the Instructor where it stands for each Competency. It never changes what a Path shows. _Avoid_: fork reading, scan

**Named reading**: The reading the Repository reading runs for one point, which the Course folder names on that point with `reading=`, with its parameters, such as `reading=job-present job=architecture`, or `reading=declared-link` for a point with no check of its own, where only the link the Student gives is checked. The Engine provides the readings, and the Course chooses which point uses which. Each says what it does not see, and the Evidence panel shows that beside the fact. It is not built yet: the Engine itself still holds what the Repository reading looks for on each point.

**Link check**: What the Repository reading checks of the link a Student gives for a point they rate at the top level, whatever the point's Named reading: that it exists, is on their Evidence Project, is their own work and dates from before the Reading Day. It never judges what the link shows, and a link it cannot read is "not verified", never "invalid". It is not built yet.

**Evidence panel**: For one Student and each Competency, shown on the home page, for the Competency open there, and at the closing step of its Path: what the Repository reading finds on their Evidence Project, as the Roster names it or as the Student changed it. At the closing step it faces the Self-assessment, point by point: one row per point of the Competency, in the Course's order, with the point's id, Band and statement once, the Student's level on the left and, on the right (under it on a narrow screen), the facts found for it, never a grade; or, for a point not found yet, its _to get there_; or, for a point the Repository reading cannot see, that the Student shows it at the Eval; or, for a point it does not look for, that the Evidence Plan can say where it shows. What it finds beyond the Competency's points, such as C1's changed files, shows once above them, in the right column beside the closing step's text, as a Step's Schema sits beside its text. A point it finds, with a link, that the Student has not rated yet comes set to the top level of the Scale with that link, until the Reading Day; nothing is sent before the Student sends the Self-assessment. On the home page it shows a summary instead: on which points it finds something and on which nothing yet, with a link to the closing step. When it could not read the Evidence Project, it says why, and that it is not a zero. What it showed at the closing step is kept with their Evidence Plan. _Avoid_: fork panel

**Credit**: Whose work a fact of the Evidence panel shows: the Student's own, or the code of a Course's branch that their Evidence Project is built on, named by that branch. A point whose facts are all credited to a Course's branch is **received from the course**: neither found nor nothing found yet, it counts as found once a fact credited to the Student supports it.

### What the Instructor sends

**Evidence reading**: The chain from a Student's evidence to its **record**, read by the Eval and their Feedback Letter, never the Student: the facts found, a Reading Day level for each point and a Provisional Band for each Competency, proposed or validated; or that there is nothing to read. The evidence is their Evidence Project or, when it cannot be shown, a folder of videos, text and screenshots. Only the Repository reading and a fake record exist yet.

**Reading Day level**: The Scale's level the Evidence reading proposes, and the Instructor validates, for a Student's point, with its reason: proven when above the lowest and backed by a fact credited to them, else declared and not verified. The top level needs their own proof, so it can be below their rating. Only a fake is built.

**Provisional Band**: A Student's Band on a Competency before the Eval confirms or moves it, proposed and validated like a Reading Day level. It follows, by the Band's one rule, from their Reading Day levels or, before the Reading Day, their Self-assessment as their Feedback Letter corrects it. Besides the Band's five, it can be "Solid, to be justified": Solid's line holds but the Basic point is at the lowest level, so a _justification_ question decides between Solid and Needs Work. Only a fake is built.

**Feedback Letter**: What the Instructor sends each Student about their evidence, one section per Competency. Version 1, before the Reading Day, names each Competency's Provisional Band, from their Self-assessment as the letter corrects it, and gives hints on their Evidence Plan; it names no Banding Anchor, Locked answer or Eval question. Later versions are not built yet. The Engine's `feedback-letter` plugin, not an Instance, drafts it from the Student's Store in the Instructor's Course repository and publishes it where the Course's rules say, once the Instructor approves. _Avoid_: report, feedback, review

**Proposal**: AI's reading of one Eval answer, for the Instructor only, kept as a Store entry marked as AI's: the point, a level of the Scale or, for a _justification_ question and the Changed constraint, a verdict, "yes" or "not yet", a verbatim quote or that it was dropped, the flags _borderline_ and _strong after Defocus_, whether the link was read, and the Student's refreshed summary. Never a Band. Only the Store's entry is built yet. _Avoid_: grade, mark, score

**Desk note**: What the Instructor asked a Student at the desk during the Eval and what settled it, kept as a Store entry tied to the Eval answer it is about, so that the Feedback Letter can cite it. Only the Store's entry is built yet.

### Time

**Calendar**: A Course's Close and Reading Day, and the time zone it shows them in, set in the Course folder's settings. Each Course keeps its own.

**Close**: The instant a Course's Practice stops taking new answers, set in the Course folder's settings, in the Course's time zone. After it and until the Reading Day, a Self-assessment level only moves up to the top level of the Course's Scale, with a link to the work, so the Self-assessment cannot be rewritten to look better than the Practice was; the Evidence Plan and Evidence Project stay editable. _Avoid_: deadline, cut-off

**Reading Day**: The instant from which the Instructor reads each Student's Evidence Project, set in the Course folder's settings, in the Course's time zone, and never before the Close. Nothing sent after it is read. _Avoid_: deadline, freeze

### Where it is kept

**Store**: Where every Send is kept, with every version, as dated entries: a Student's current state is the latest entry of each kind. It speaks the domain, never its backend, and checks no rule: its callers decide what may be sent, and when; an Instance sets which repository, label and data branch hold it. _Avoid_: database, persistence, storage
