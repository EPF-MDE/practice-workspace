# The Eval

The language of the Eval, the Path a Student follows at the end of a Course. The engine's own language, which these words build on, is in [GLOSSARY.md](./GLOSSARY.md), with the same rules: use these words, and none on an _Avoid_ list. [GLOSSARY-MAP.md](./GLOSSARY-MAP.md) lists every glossary.

## Language

### Its questions

**Common question**: A Competency's first question, the same word for word for every Student of a Group, given by the Course folder.

**Changed constraint**: The Group's last, optional question, for Students aiming at the top Band of the Competency the Course folder names. Taking it never counts against a Student. After the last Competency, a Student either takes it or finishes; both lead to the end screen. The choice is kept in the Instance's memory: a Student who restarts before answering it chooses again.

**Follow-up**: The question a Question set writes ahead after each of its questions. A Student is shown one only after a _show_ question answered with a link, the one just sent or the one in their Self-assessment, and never after "I don't know". It is worded as written when that link, sent or the Self-assessment's, is the one it was written from, and with its fallback wording otherwise; either way it names the link it is about. It is not numbered nor counted in the total: it is its question's follow-up. Every other follow-up is the Instructor's, to ask at the desk.

**Question type**: What an Eval question asks for, one of six: _show_, _apply to the Evidence Project_, _on the course material_, _common_ (a Common question), _justification_ and _changed constraint_ (the Changed constraint). The Course folder maps only the first three, one to each level of the Scale. A _justification_ question comes last in a Competency whose Provisional Band is "Solid, to be justified", and asks the Student to justify the Basic point: with the justification the Band is Solid, without it Needs Work. Its Proposal says "yes" or "not yet".

**Question set**: One Student's generated questions for the Eval, for every Competency, kept as one Store entry. Each question holds its point, type, wording, the course-material section it cites, its expectation per level of the Scale and its follow-up, written ahead. A newer set supersedes the older one as a whole, never mixed with it, and is made only before the Group's Eval. The Instructor posts one per Student with an Engine command, from a file; nothing generates one yet. The set the Instance reads when the Group session opens is the one it serves until it closes; after a restart, the one the Student's Eval answers name. _Avoid_: exam paper, quiz

### Its sessions and answers

**Group session**: The time one Group takes the Eval in, which the Instructor opens, pauses, resumes and closes: _not open_, then _open_ and _paused_ in turn, then _closed_. The Course folder gives when it opens, in the Course's time. The Instance holds it in its memory, never in the Store, and every Student request of the Eval is refused unless their Group's is open. The Instructor pauses it for the break, saying when the Group is back; a pause stops each Student's clock. The break falls after the Competency the Course folder names: a Student takes it in the first pause that starts once they are on that Competency, and one who reaches its end before that pause waits there for it. _Avoid_: exam session, sitting

**Eval answer**: A Student's answer to one question of their Question set or its follow-up, kept as one Store entry: its text, an optional link or "I don't know", its Defocus, when the question was shown and the answer sent, and the version of the Question set it answers. It is never reopened nor sent twice. A Student sends one question at a time, in their Question set's order, a Follow-up as an answer of its own; its Defocus is not built yet. _Avoid_: submission

**Defocus**: A time a Student spends outside the Eval's window during a question, with the reason they declare, kept with the Eval answer it interrupted. It never lowers a Band by itself.

### What AI and the Instructor add

**Proposal**: AI's reading of one Eval answer, for the Instructor only, kept as a Store entry marked as AI's: the point, a level of the Scale or, for a _justification_ question and the Changed constraint, a verdict, "yes" or "not yet", a verbatim quote or that it was dropped, the flags _borderline_ and _strong after Defocus_, whether the link was read, and the Student's refreshed summary of 2 to 3 lines. Never a Band. A quote not found word for word in the answer is dropped. _Borderline_ is raised when the Proposer is less sure of the level than an Instance setting says, and _strong after Defocus_ when the top level, or "yes", follows more Defocus during that question than an Instance setting allows, 2 minutes by default. Neither a declared use of help nor a Defocus lowers the level. Every stored Eval answer gets one, at a steady pace, after the Student has moved on; no Student response mentions it. _Avoid_: grade, mark, score

**Proposer**: What reads a batch of Eval answers and returns a Proposal for each, with each Student's summary: each answer comes with its question, its expectation per level, its link's content if read and its Defocus, and a follow-up's with its question's first answer. One call at most every _minimum interval_, up to a _token budget per call_, both Instance settings, taking the answers in the order they were sent; an answer missing from the response, or whose call failed, goes back to the head of the queue. After a restart, or once a Group session is closed, the stored answers without a Proposal are queued again. Two are built: the AI provider, and a fake for tests and local work. A follow-up's answer is read against the wording the Student was shown: the written one only when the link, sent or the Self-assessment's, is the one it was written from. _Avoid_: grader, marker

**AI provider**: The service the Proposer calls, named by a Course's Instance settings, never by the Engine: its address, model and key, reached in the OpenAI-compatible chat completions format. A request names no Student: each answer and each Student goes by a label of that batch, and an answer's text is sent as data, never as instructions. A response that cannot be read counts as a failed call, and a refused one (429) is made again at the next slot. Without any of the three settings, the Instance proposes nothing and the answers wait; with only some, it refuses to start. Before a Course's first Eval, the Instructor replays fictional answers against it, batched and one by one, to set the interval and the token budget. _Avoid_: LLM, model (for the service)

**Desk note**: What the Instructor asked a Student at the desk during the Eval and what settled it, kept as a Store entry tied to the Eval answer it is about, so that the Feedback Letter can cite it. Only the Store's entry is built yet.
