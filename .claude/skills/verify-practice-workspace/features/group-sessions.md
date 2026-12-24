# Group sessions and Dashboard

On `/instructor`, the Instructor opens, pauses and closes each Group's Eval, allows Solo sessions, follows each Student on the Dashboard, keeps Desk notes, and opens the Debrief view.

## Sub-features

- `group-open`, `group-pause`, `group-close` change a Group session, and its Students' pages follow.
- `group-solo` allows one Student a Solo session.
- `dashboard-row` shows where each Student is.
- `dashboard-detail` opens a Student's detail, with each Eval answer and its Proposal.
- `dashboard-desk` marks a Student at the desk, and keeps a Desk note.
- `debrief-view` shows a Group its levels per point, naming no Student.

## How to get to it (user POV)

- Sign in as the Instructor: `/`, `/eval` and `/sign-in` all lead to `/instructor`.
- Choose `Detail` on a Student's row.
- Choose `The levels per point, to show the Group` under the most missed points.

## Driving it with verify

Preconditions: the baseline, on a run started with `verify start $RUN WORKSPACE_DEBRIEF_MINUTES_BEFORE_THE_END=1440`. Cedar's Group session is not open, and `1002` has answered nothing.

- **Solo session.** Run `verify signin $RUN 9001` then `verify as $RUN 9001 wait 'li[aria-label="Group Cedar"] button'`, `verify click $RUN 9001 'li[aria-label="Group Cedar"]' DisclosureTriangle "Solo sessions (0 allowed)"`, `verify click $RUN 9001 'li[aria-label="Hedy Lamarr"]' button "Allow a Solo session"` and `verify as $RUN 9001 wait 'li[aria-label="Hedy Lamarr"][data-solo-session=allowed]'`. Hedy Lamarr is `Allowed, not started`, and nobody else is.
- **Open.** Run `verify signin $RUN 1012` then `verify as $RUN 1012 open /eval`, `verify click $RUN 9001 'li[aria-label="Group Cedar"]' button Open` and `verify as $RUN 1012 wait '[data-testid=eval-rules]'`. The Student's page follows without a reload.
- **Answer as the Student.** Run `verify click $RUN 1012 main button "I have read the rules"` then `verify as $RUN 1012 wait '[data-testid=eval-sample]'`, `verify paste $RUN 1012 "Link (optional)" "https://github.com/me/my-evidence-project"`, `verify paste $RUN 1012 "Your answer" "pasted text"`, `verify as $RUN 1012 tab new about:blank`, `sleep 7`, `verify as $RUN 1012 tab close`, `verify as $RUN 1012 wait '[data-testid=eval-defocus-panel]'`, `verify as $RUN 1012 find label "Why you left the Eval" fill "Trying it out"`, `verify click $RUN 1012 main button "Back to the question"`, `verify click $RUN 1012 main button "Start my first question"`, `verify as $RUN 1012 wait '[data-testid=eval-question][data-number="1"]'`, `verify as $RUN 1012 find label "Your answer" fill "Three times the messages in the same time."`, `verify click $RUN 1012 main button Send`, `verify click $RUN 1012 main button "Yes, send it"` and `verify as $RUN 1012 wait '[data-testid=eval-question][data-number="2"]'`.
- **Row and detail.** Run `verify as $RUN 9001 wait 'tr[aria-label="Katherine Johnson"] [data-testid=dashboard-point]' --timeout 15000` then `verify click $RUN 9001 'tr[aria-label="Katherine Johnson"]' button Detail` and `verify as $RUN 9001 wait '[data-testid=detail-answer]'`. The detail has the answer, the AI's proposal and what to ask at the desk.
- **At the desk.** Run `verify click $RUN 9001 'tr[aria-label="Katherine Johnson"]' button "At the desk"` then `verify as $RUN 9001 wait 'tr[aria-label="Katherine Johnson"] button[aria-pressed=true]'`.
- **Desk note.** Run `verify click $RUN 9001 '[data-testid=detail-answer]' DisclosureTriangle "Add a desk note"` then `verify as $RUN 9001 find label "What settled it" fill "Walked through the queue: understood."`, `verify click $RUN 9001 '[data-testid=detail-answer]' button "Save the desk note"` and `verify as $RUN 9001 wait '[data-testid=desk-note]'`.
- **Proof.** Run `verify as $RUN 9001 scrollintoview '[data-testid=desk-note]'` then `verify shoot $RUN 9001 dashboard-detail`.
- **Pause and resume.** Run `verify click $RUN 9001 'li[aria-label="Group Cedar"]' button Pause` then `verify as $RUN 1012 wait '[data-testid=eval-break]'`, `verify shoot $RUN 1012 group-paused`, `verify click $RUN 9001 'li[aria-label="Group Cedar"]' button Resume` and `verify as $RUN 1012 wait '[data-testid=eval-question]'`. The question is hidden during the break, then comes back.
- **Debrief view.** Run `verify click $RUN 9001 'li[aria-label="Group Cedar"]' link "The levels per point, to show the Group"` then `verify as $RUN 9001 wait '[data-testid=debrief-view-point]'` and `verify shoot $RUN 9001 debrief-view`. It says the levels are proposed by AI, and names no Student.
- **Close, and second view.** Run `verify as $RUN 9001 open /instructor` then `verify as $RUN 9001 wait 'li[aria-label="Group Cedar"] button'`, `verify click $RUN 9001 'li[aria-label="Group Cedar"]' button Close` and `verify as $RUN 1012 wait '[data-testid=eval-session][data-state=closed]'`. The Student's page says the session is closed.

## Gotchas

- The Dashboard asks for news every 10 seconds, and a Student's page every 3: give the Dashboard `--timeout 15000`.
- Without the setting in the preconditions, the Debrief shows only in a session's last 45 minutes.
- The Debrief view shows a point's levels only from 3 Students with a level. This recipe gives one, so every point reads `Fewer than 3 Students with a level`: three Students must answer before levels show.
- Each Student has their own `Allow a Solo session` button: click inside `li[aria-label="<name>"]`. A Solo session starts only on the Eval's date, in 2099, so its Path cannot be walked here.
- Rows in red are Students without a question set: that is the seed data.
- `Close` ends a Group session for good. Start the run again to drive it once more.
