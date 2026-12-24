# Practice workspace verification map

This directory is the maintained source for verifying what a Student and the Instructor see. Read this index before driving the app, then use the matching feature file as the recipe.

## Baseline preconditions

- `verify start $RUN` printed `ready`, and `verify doctor $RUN` shows no `✖`. `verify` and `RUN` are the two lines at the top of [SKILL.md](../SKILL.md).
- The Instance is fresh: nobody has sent anything. The Store is in memory, so stopping the run and starting it again is the reset.
- You started the run yourself.

## Who is who

| GitHub id | Who | What is special |
| --- | --- | --- |
| `1001` | Ada Lovelace, Willow | Has a question set for the Eval |
| `1002` | Grace Hopper, Cedar | Has a question set for the Eval |
| `1011` | Margaret Hamilton, Willow | Used for C1's Path |
| `1032` | Frances Allen, Cedar | Used for C2's Competency Check |
| `1041` | Alan Turing, Willow | Has facts found in the Repository reading |
| `1043` | Joan Clarke, Willow | Used for the closing step |
| `9001` | The Instructor | Not on the Roster |
| `999` | Nobody | Not on the Roster |

Everyone else is in `demo-course/roster.csv`. Willow's service is Lendly and Cedar's is Skywatch: a Student who sees the other one is a bug.

## Driving conventions

- Treat every command as literal, and run the bullets in order.
- Restart the run before you repeat a recipe that sends something: a Send is never undone, and a Competency Check keeps its first answer.
- Each recipe has its own Students, so recipes can share a run. The exceptions are `eval.md` and `group-sessions.md`, which both drive the Instructor's browser: do one after the other, or give each its own run.

## Proof and skip reporting

- Capture the action and the resulting state, with `verify shoot`.
- For a Send, add the second view its recipe names.
- Name the feature, the entry point and the GitHub id with every artefact.
- Report an unreachable path with the command tried and the precondition not met. Never report it as verified through another path.

## Feature entry contract

Each file has an H1, one paragraph on what the person sees, then four H2s in this order: `Sub-features`, `How to get to it (user POV)`, `Driving it with verify`, which starts with `Preconditions:`, and `Gotchas`. Use the words of the glossaries that `GLOSSARY-MAP.md` lists.

## Features

- [Sign-in](./sign-in.md): sign in, refusal, sign out, and who may open what.
- [A Path's Steps](./path-steps.md): answers, the Locked answer, a drawing, a Competency Check, drafts.
- [The closing step](./closing-step.md): Self-assessment, Evidence Project, Evidence Plan and its Confirmation.
- [Home page and Evidence panel](./home-page.md): Competencies, the Repository reading summed up, a question to the Instructor.
- [The Eval](./eval.md): Rules screen, Sample question, Eval answers, Defocus.
- [Group sessions and Dashboard](./group-sessions.md): open, pause and close a Group, Solo sessions, the Student's detail, Desk notes, the Debrief view.

Not mapped yet: C3's Path, the Challenge and its Redo, the end screen of the Eval, what changes after the Close and the Reading Day, the two command-line programs `python -m app` and `python -m app.posting`, and the plugins.
