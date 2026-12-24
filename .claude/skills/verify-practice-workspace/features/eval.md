# The Eval

On `/eval`, a Student waits for their Group session, reads the rules, tries the Sample question, then answers one question at a time. Pasting into an answer is blocked, and time outside the window is a Defocus to explain.

## Sub-features

- `eval-wait` follows the Group session without a reload.
- `eval-rules` shows the Rules screen first.
- `eval-sample` asks for a pasted link, a refused paste and a short Defocus before the first question.
- `eval-answer` stores an Eval answer after a confirmation, then shows the next question.
- `eval-defocus` asks why the Student left, and adds up the time.
- `eval-draft` keeps the Eval draft through a reload.

## How to get to it (user POV)

- Open `/eval` while signed in as a Student. No link leads there from the Home page.

## Driving it with verify

Preconditions: the baseline. Willow's Group session is not open, and `1001` has answered nothing.

- **Wait.** Run `verify signin $RUN 1001` then `verify as $RUN 1001 open /eval` and `verify as $RUN 1001 wait --text "The Eval is on 20 April 2099"`.
- **Open the Group.** Run `verify signin $RUN 9001` then `verify as $RUN 9001 wait 'li[aria-label="Group Willow"] button'`, `verify click $RUN 9001 'li[aria-label="Group Willow"]' button Open` and `verify as $RUN 1001 wait '[data-testid=eval-rules]'`. The Student's page follows by itself.
- **Rules.** Run `verify click $RUN 1001 main button "I have read the rules"` then `verify as $RUN 1001 wait '[data-testid=eval-sample]'`. `Start my first question` is disabled.
- **Sample pastes.** Run `verify paste $RUN 1001 "Link (optional)" "https://github.com/me/my-evidence-project"` then `verify paste $RUN 1001 "Your answer" "pasted text"` and `verify as $RUN 1001 wait '[data-testid=eval-paste-refused]'`. The link stays, and the answer stays empty.
- **Sample Defocus.** Leave for another tab, and come back. Run `verify as $RUN 1001 tab new about:blank` then `sleep 7`, `verify as $RUN 1001 tab close`, `verify as $RUN 1001 wait '[data-testid=eval-defocus-panel]'`, `verify as $RUN 1001 find label "Why you left the Eval" fill "Trying it out"` and `verify click $RUN 1001 main button "Back to the question"`.
- **First question.** Run `verify click $RUN 1001 main button "Start my first question"` then `verify as $RUN 1001 wait '[data-testid=eval-question][data-number="1"]'`. It reads `Question 1 of 9`, about Lendly.
- **Draft.** Run `verify as $RUN 1001 find label "Your answer" fill "Twice the loans: one every 3 seconds."` then `verify as $RUN 1001 find label "Link (optional)" fill "https://example.org/me"`, `verify as $RUN 1001 wait 1500`, `verify as $RUN 1001 reload` and `verify as $RUN 1001 wait --fn "document.querySelector('textarea')?.value.startsWith('Twice')"`. The draft is back.
- **Defocus.** Run `verify as $RUN 1001 tab new about:blank` then `sleep 7`, `verify as $RUN 1001 tab close`, `verify as $RUN 1001 wait '[data-testid=eval-defocus-panel]'`, `verify shoot $RUN 1001 eval-defocus`, `verify as $RUN 1001 find label "Why you left the Eval" fill "Read the docs."`, `verify click $RUN 1001 main button "Back to the question"` and `verify as $RUN 1001 wait '[data-testid=eval-defocus]'`. The time away shows on the question.
- **Send.** Run `verify click $RUN 1001 main button Send` then `verify click $RUN 1001 main button "Yes, send it"` and `verify as $RUN 1001 wait '[data-testid=eval-question][data-number="2"]'`. It reads `Question 2 of 9`.
- **Proof.** Run `verify shoot $RUN 1001 eval-question-2`.
- **Second view.** Run `verify as $RUN 9001 wait --text "Question 2 of 9" --timeout 15000` then `verify as $RUN 9001 get text 'tr[aria-label="Ada Lovelace"]'` and `verify shoot $RUN 9001 eval-dashboard`. The Dashboard has the Student on question 2, with their Defocus and a proposed level.

## Gotchas

- Only Ada `1001`, Margaret `1011` and Alan `1041` in Willow, and Grace `1002`, Katherine `1012` and Mary `1022` in Cedar, have a question set. For anyone else the Dashboard says `No question set`: that is the seed data.
- The Sample question ignores an absence under 5 seconds. In a real question every absence counts, a reload included.
- `press Meta+v` pastes nothing in agent-browser: use `verify paste`. It refuses a visible browser, whose clipboard is the machine's own.
- `Send` is disabled while the answer is empty; `I don't know` is always there. An answer sent is never reopened.
- The levels come from a fake Proposer, so they say nothing of what Claude would propose. `npm run rehearse` tries the real one.
- `/eval` leads the Instructor back to `/instructor`.
