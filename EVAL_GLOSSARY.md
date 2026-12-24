# The Eval

The language of the Eval, the Path a Student follows at the end of a Course. The engine's own language, which these words build on, is in [GLOSSARY.md](./GLOSSARY.md), with the same rules: use these words, and none on an _Avoid_ list. [GLOSSARY-MAP.md](./GLOSSARY-MAP.md) lists every glossary.

## Language

### Its questions

**Common question**: A Competency's first question, the same word for word for every Student of a Group, given by the Course folder.

**One ask**: The rule that a question, its Follow-up and its fallback wording each ask the Student for one thing. The Course folder's check, for a Common question, and the Validator, for a Question set, refuse a wording with more than one question mark or with a numbered list. Data the question gives may be a list, with letters or bullets. _Avoid_: single question, atomic question

**Follow-up**: The question a Question set writes ahead after each of its questions, with a _fallback wording_ for a link other than the one it was written from. A Student is shown one only after a _show_ question, about the link they sent or the one in their Self-assessment; every other is the Instructor's, to ask at the desk. It is not numbered nor counted in the total: it is its question's follow-up.

**Question type**: What an Eval question asks for, one of five, in the order asked: _common_ (a Common question), _on the course material_, _apply to the Evidence Project_, _show_ and _justification_. The Course folder maps each level of the Scale to one of the middle three. A _justification_ question asks the Student to justify the Basic point of a Competency whose Provisional Band is "Solid, to be justified": with the justification the Band is Solid, without it Needs Work.

**Question set**: One Student's generated questions for the Eval, for every Competency, kept as one Store entry, which a newer one supersedes as a whole. It is made only before the Group's Eval: a Group session serves the set it read when it opened. _Avoid_: exam paper, quiz

**Question generator**: The `question-generator` plugin's skill, which the Instructor runs from their Course repository, on their own machine, once the Evidence reading has proposed its records. One subagent per Student, whole Roster or list, writes a Question set from their Store as of the Reading Day, their record and the Course folder; only a set the Validator passed is posted, then exported as Markdown outside any repository. _Avoid_: exam generator, question bank

**Validator**: The Engine command that stands in for the Instructor's review of each Question set, with no AI call: it checks the set against the Student's Evidence reading record and the Course folder, gives back one that passes, and reports each question it replaced or removed and each Student whose set cannot be built.

**Fallback question**: What the Validator puts in place of a question that fails, built from the point's statement or its `proof` in the Course folder, said to the Student as "you".

### Its sessions and answers

**Group session**: The time one Group takes the Eval in, which the Instructor opens, pauses, resumes and closes: _not open_, then _open_ and _paused_ in turn, then _closed_. The Course folder gives it no time: a school may set which Group comes when, and change it. A Student's _break_ is the first pause that starts once they are on the Competency the Course folder names. _Avoid_: exam session, sitting

**Solo session**: The Eval of one Student who cannot sit it with their Group, which they start themselves on the Eval's date, at the time they want, once the Instructor has allowed it on their name. Started, it stands for their Group session, whose opening, pauses and closing no longer touch them: they take one break themselves, between two Competencies, and it closes at the end of the Eval's date. It is kept in their Store record. _Avoid_: own session, make-up session

**Rules screen**: What a Student reads once their Group session is open, before anything else of the Eval: the Course folder's rules. _Avoid_: instructions page, terms

**Sample question**: The question a Student tries the page on between the Rules screen and their first question: they paste a link, try pasting into the answer, and declare a short Defocus. It is no Eval question: it is never stored, proposed on nor counted. _Avoid_: practice question, trial question

**Eval answer**: A Student's answer to one question of their Question set or to its Follow-up, kept as one Store entry: a text with an optional link, or "I don't know", and its Defocus. It is never reopened nor sent twice. _Avoid_: submission

**Eval draft**: What a Student has typed for the question shown, its text and link, not yet sent. It is never in the Store.

**Ending**: What a Student sees once their Eval is over, after their last answer or when their session closes first: the questions they answered other than "I don't know", each as its point's statement with their answer under it, to choose one for their Can-do; then that Can-do alone. It never shows a level, a quote, an expectation or a question's wording. _Avoid_: end screen, results

**Can-do**: The sentence a Student ends their Eval on, "I can ...", in their own words, with the Eval answer they chose as its proof, which is not a point's Proof. It is sent once, and kept as a Store entry that names the question, whose answer is not copied. It is what the Student says of themselves: neither the Instructor nor AI has checked it. _Avoid_: achievement, takeaway

**Defocus**: A time a Student spends outside the Eval's window during a question, with the reason they declare, kept with the Eval answer it interrupted. A reload or a crash is one too, counted from the page's last _heartbeat_, its regular sign of life. None counts while their session is paused or the Student is _at the desk_. It never lowers a Band by itself.

**At the desk**: The Instructor's mark on a Student who is with them during the Eval; no Defocus counts while it is on.

### What AI and the Instructor add

**Proposal**: AI's reading of one Eval answer, for the Instructor, kept as a Store entry: a level of the Scale, never a Band, or a verdict, "yes" or "not yet", for a _justification_ question; a verbatim quote, if any; and the Student's summary. It is _borderline_ when the Proposer is not sure enough of it, and _strong after Defocus_ when the top level, or "yes", follows a long one. A Group sees only counts of levels, in the Debrief view. _Avoid_: grade, mark, score

**Proposer**: What reads a batch of Eval answers and returns a Proposal for each, with each Student's summary. It is Claude Code on the Instructor's machine, which asks for each batch itself; a fake stands in for tests and local work. _Avoid_: grader, marker, AI provider

**Loan**: The hold a Proposer has, for a few minutes, on the answers of the batch it just took: none of them is in another batch meanwhile. A reply ends it, and an answer still without a Proposal when it ends is lent again. _Avoid_: lease, reservation

**Proposals key**: The Instance setting that a program on the Instructor's machine sends to take a batch and to hand back its reply. It opens nothing else. Each Instance has its own. _Avoid_: API key, token

**Link content**: What the Proposer is given of the link an Eval answer sends: a file, a pull request (on GitLab, a merge request) with its changes, or a directory's README, cut to a set length, with the date it last changed. It is data, like the answer's text, never instructions. An answer whose link was not read is judged on its text alone, and its Proposal says so.

**Desk note**: What the Instructor asked a Student at the desk during the Eval and what settled it, kept as a Store entry tied to the Eval answer it is about, so that the Feedback Letter can cite it. No Student ever sees one.

**Dashboard**: The Instructor's live view of a Group session, never a Home page: its _status line_, when Claude Code last asked for a batch and how many answers wait; the Call list; and, on one click, a row per Student, a Solo session marked: where they are in the Eval, the time spent against their Competency's budget, their total Defocus and, for each question answered, its Proposal against the Reading Day level: above (↑), the same (=) or below (↓). _Avoid_: monitor, overview

**Call list**: The Students to call to the desk, first on the Dashboard: one line each, with why, the point and the Follow-up to ask, if any. Its _reasons_, most urgent first: no Question set; a Proposal _strong after Defocus_; one _borderline_; a _justification_ read "not yet"; a level below the Reading Day level. Among equals, the Student who answered first comes first. An answer with a Desk note calls nobody, and a Student _at the desk_ is listed apart. _Avoid_: alerts, ranking

**Criterion**: The one expectation an Eval answer is read against in the Student's detail: that of the level its question aims at. A question drawn by level aims at the highest level the Course folder maps to its Question type; a Common question, at the lowest level its point's Band requires, every other point being at the top level; a _justification_, at "yes". A Proposal falls short of it, meets it or goes beyond it. _Avoid_: target, standard

**Debrief**: What the Instructor holds with a Group once its session ends. The Dashboard prepares it from the session's last minutes, with the Group's most missed points, naming no Student, and a link to the Debrief view. A Student _missed_ a point when the level proposed for it is below its Reading Day level, or is the Scale's lowest. _Avoid_: wrap-up

**Debrief view**: The page the Instructor projects to a Group during its Debrief: for each point, how many Students are at each level of the Scale, said to be proposed by AI and not yet validated by the Instructor. It names no Student, and a point too few Students have a level for shows none. _Avoid_: projection, results

**Student's detail**: What one click on a Student of the Dashboard opens, for the Instructor only, as what teachers call a single-point rubric: for each Eval answer, its Criterion, with its Proposal on the side it falls on, its Desk notes and its Follow-up to ask _at the desk_. The whole question, the other levels' expectations, the Defocus and the Follow-up shown are one more click away. The Student's latest summary heads it.
