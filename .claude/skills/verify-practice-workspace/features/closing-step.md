# The closing step

At the end of a Path, a Student rates each point in their Self-assessment, declares their Evidence Project, and confirms the Evidence Plan drafted from their ratings.

## Sub-features

- `closing-rate` drafts the Evidence Plan as points are rated.
- `closing-send` stores the Self-assessment.
- `closing-access` checks that the course can read the declared Evidence Project.
- `closing-confirm` confirms the Evidence Plan with one example to show at the Eval.
- `closing-home` shows the confirmed Evidence Plan on the Home page.

## How to get to it (user POV)

- Scroll to `Close C1`, the last Step of a Path.
- Choose `Open “Close C1”` under `Your Evidence Plan` on the Home page.

## Driving it with verify

Preconditions: the baseline. `1043` has sent nothing.

- **Open.** Run `verify signin $RUN 1043` then `verify as $RUN 1043 wait '[data-testid=evidence-panel-project]'`, `verify click $RUN 1043 body link "Open “Close C1”"` and `verify as $RUN 1043 wait 'section#closing [data-testid="point-C1.a"]'`. The Path opens at its closing step.
- **Rate a point.** Run `verify as $RUN 1043 check 'section#closing input[name="level-C1.a"][value=understand]'` then `verify as $RUN 1043 find label "Your Evidence Plan" text`. The Evidence Plan now has a `C1.a (Basic), I understand` block.
- **Send.** Run `verify click $RUN 1043 'section#closing' button "Send my Self-assessment"` then `verify as $RUN 1043 wait 'section#closing [data-testid=sa-sent]'`. It reads `Version 1 sent`.
- **Check access.** Run `verify as $RUN 1043 find label "The Evidence Project: its https address, a repository or any other link" fill "https://github.com/joan/bakery"` then `verify as $RUN 1043 find label "A note saying what to read" fill "The README, then pull request 3"`, `verify click $RUN 1043 'section#closing' button "Check access"` and `verify as $RUN 1043 wait --text "the course GitHub App can read joan/bakery"`.
- **Confirm.** Run `verify as $RUN 1043 find label "One example you will show at the Eval" fill "The orders timeout on my bakery."` then `verify click $RUN 1043 'section#closing' button "Confirm my Evidence Plan"` and `verify as $RUN 1043 wait 'section#closing [data-testid=plan-sent]'`. It reads `Version 1 confirmed`, and the declared Evidence Project is `joan/bakery`.
- **Proof.** Run `verify as $RUN 1043 scrollintoview 'section#closing [data-testid=plan-sent]'` then `verify shoot $RUN 1043 closing-confirmed`.
- **Second view.** Run `verify as $RUN 1043 open /` then `verify as $RUN 1043 wait --text "Evidence Plan confirmed"`, `verify as $RUN 1043 scrollintoview '[data-testid=home-plan]'` and `verify shoot $RUN 1043 closing-home`. The Home page shows the plan and when it was confirmed.

## Gotchas

- `Send my Self-assessment` stays disabled while a point rated `I have done it` has no link to the work.
- `Confirm my Evidence Plan` stays disabled until the Self-assessment is sent and the example is filled.
- The access check is a fake: a GitHub address with `private` in it is refused, any other is readable. It proves the screen, not the GitHub App.
- The Demo course's Close is in 2099, so nothing here shows what changes after it.
