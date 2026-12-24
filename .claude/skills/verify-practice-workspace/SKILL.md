---
name: verify-practice-workspace
description: Drive the real Practice workspace in a browser, on the Demo course, and capture evidence that a screen or a behaviour works. Use to verify a change to the front end, the API behind a screen, sign-in, a Student's Path, the closing step, the Evidence panel, the Eval, the Dashboard or the Debrief, or to reproduce a bug as a Student or the Instructor would meet it.
---

# Verify the Practice workspace

The surface is a web UI: a React front end that a FastAPI back end serves on one port. `scripts/verify.js` starts an Instance of the Demo course with a fake sign-in, a Store in memory and recorded Repository readings, and drives it with [agent-browser](https://github.com/vercel-labs/agent-browser). Nothing it does reaches GitHub, PostHog or a real Course.

This skill proves behaviour on the running app. `npm run check` still has to pass, and a change to the screen still needs `npm run screenshots`.

Start every Bash call from the repository root with these two lines, since shell state does not last from one call to the next. Take a run name of your own: lowercase letters, digits and hyphens.

```bash
RUN=my-change
verify() { node .claude/skills/verify-practice-workspace/scripts/verify.js "$@"; }
```

## Launch

```bash
verify start $RUN
```

It rebuilds the front end if `frontend/dist` is stale, takes a free port, and returns once `/api/health` answers, in about 5 seconds. The app is usable at that point: the Store is in memory and starts empty, so there is no migration, and the Roster, the question sets and the readings come from files. It prints `ready` with the address, and the evidence folder. If it says a folder is missing, run `npm run setup` once.

Add Instance settings after the name, such as `verify start $RUN WORKSPACE_DEBRIEF_MINUTES_BEFORE_THE_END=1440`.

The back end does not reload. After an edit under `backend/app`, `demo-course` or `frontend`, stop the run and start it again.

## Doctor

```bash
verify doctor $RUN
```

Read-only. It checks that the process is the one this run started, that it alone holds the port, that health answers, that the commit, back end, Demo course and front-end build are the ones on disk, and that Ada Lovelace can sign in. Run it after `start`, and whenever something looks off. On any `✖`, do not drive the Instance: stop it and start it again.

## Drive

Read [features/README.md](features/README.md), then follow the file of the feature you verify. Everyone is named by their GitHub id and has their own browser, so a Student and the Instructor stay signed in side by side.

| Command | What it does |
| --- | --- |
| `verify signin $RUN 1001` | Opens the fake sign-in as that person: a Student of `demo-course/roster.csv`, or `9001`, the Instructor |
| `verify as $RUN 1001 open /eval` | Any agent-browser command, in that person's browser; `open` takes a path of the Instance |
| `verify click $RUN 1001 'section#transfer' button "Send my answer"` | A real click on the one element with that role and exact name inside a CSS scope; it lists what the scope holds when there is not exactly one |
| `verify paste $RUN 1001 "Link (optional)" "https://example.org"` | A real paste into the field of that label |
| `verify draw $RUN 1001 redraw Borrow Queue` | Draws labelled boxes, joined by arrows, with the mouse on that Step's canvas |
| `verify shoot $RUN 1001 my-proof` | Saves the evidence below |

Find a handle with `verify as $RUN 1001 snapshot -i -s 'section#transfer'`. Prefer, in this order: the role and name through `click`, a Step's `section#<step id>`, a `data-testid`, a field's `name`. Wait for the state you expect (`wait <selector>`, `wait --text "..."`), never for a fixed time. A wait gives up after 10 seconds.

`verify.js` exits non-zero when a command fails, so join the commands of a journey with `&&`, or put `set -e` in a subshell: the first failure is the one to read.

## Evidence

`shoot` writes `<name>.png` and `<name>.txt` to `screenshots/verify/<run>/`, which git ignores. The text file holds the GitHub id, the address, the commit and the whole accessibility tree; the picture holds only the visible part, so run `scrollintoview` first. The Instance's log is there too, in `instance.log`.

A proof meets all of these:

- It follows the path a Student or the Instructor would, through the screen. Neither `eval` that clicks or sets state, nor a direct API call, proves a journey.
- It shows the action and the state it led to: one capture before, one after.
- It checks the side effect from a second view: reload the page, open the Home page, or look at the Instructor's Dashboard. A "sent" message alone does not prove that the Store kept the Send.
- It says what is faked. GitHub sign-in, the Store, the Repository reading, the access check and the Proposer are fakes here, so this proves nothing about GitHub's side or about what Claude proposes.

Read each picture before you report it. The evidence shows only the Demo course: never drive a real Course's Instance with this skill.

## Cleanup

```bash
verify stop $RUN
```

It closes this run's browsers, stops the process this run started, checks that its port is free, and keeps `screenshots/verify/<run>/`. Run it after a failed attempt too. Never stop anything by process name: other runs, or the Instructor's own `npm run demo` on port 8000, may be up.

Runs are isolated by port, memory and browsers, so several can go side by side, in one checkout or several. Two agents never share a run.
