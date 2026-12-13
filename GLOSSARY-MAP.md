# Glossary map

Where each of the repository's words is defined. Every word lives in one glossary only, and every glossary has the same rules: use its words, and none on an _Avoid_ list, in code, tests, API and screen text. This map defines no word.

- [GLOSSARY.md](./GLOSSARY.md): the engine and its Courses, its People, what a Student follows and sends, what the Instructor sends, its Time and its Store. Read it before any change.
- [EVAL_GLOSSARY.md](./EVAL_GLOSSARY.md): the Eval's questions, Group sessions, Eval answers, Proposals and Desk notes. Read it before a change to the Eval, its pages or its Store entries.
- [REPOSITORY_READING_GLOSSARY.md](./REPOSITORY_READING_GLOSSARY.md): the Repository reading, its Named readings and Link check, the Evidence panel and its Credit. Read it before a change to what the engine reads of a repository or shows in the Evidence panel.
- [FACTORY_GLOSSARY.md](./FACTORY_GLOSSARY.md): the Software Factory that builds the engine, its Doors, reviews and releases. Read it before a change to `.sandcastle/`, `.claude/skills/`, the workflows or a changeset.

## Relationships

- `EVAL_GLOSSARY.md` builds on the words of `GLOSSARY.md`: Student, Group, Competency, Point, Scale, Band, Provisional Band, Instructor, Store.
- `GLOSSARY.md` names the Eval itself, and its Provisional Band and Feedback Letter use the Eval's words: a _justification_ question, an Eval question.
- `REPOSITORY_READING_GLOSSARY.md` builds on the words of `GLOSSARY.md`: Evidence Project, Competency, Point, Course folder, Upstream repository. `GLOSSARY.md` uses its words in turn: Repository reading, Evidence panel.
- `FACTORY_GLOSSARY.md` builds on the words of `GLOSSARY.md`: the Engine, a Course. No engine glossary uses its words.

A new word goes in the glossary of its subject. A glossary that nears the token limit is split by subject, and the new one gets its line here.
