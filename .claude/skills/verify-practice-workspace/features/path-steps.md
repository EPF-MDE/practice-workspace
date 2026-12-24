# A Path's Steps

On `/competencies/C1`, `C2` or `C3`, a Student reads, answers and draws one Step at a time, and sees the Instructor's answer only once their own is stored.

## Sub-features

- `path-open` opens a Competency's Path from the Home page.
- `path-answer` stores an answer, then shows the Locked answer.
- `path-version` sends a new version of an answer.
- `path-draft` keeps what is typed and not sent, through a reload.
- `path-drawing` sends a drawing, then shows the Reference Drawing and its check points.
- `path-check` corrects a Competency Check, and keeps the first answer only.

## How to get to it (user POV)

- Choose `Open the path, 40 minutes` on the Home page, under the open Competency.
- Follow a Step's number in the bar at the top of the Path.

## Driving it with verify

Preconditions: the baseline. `1011` and `1032` have sent nothing.

- **Open C1.** Run `verify signin $RUN 1011` then `verify as $RUN 1011 wait '[data-testid=evidence-panel-project]'`, `verify click $RUN 1011 body link "Open the path, 40 minutes"` and `verify as $RUN 1011 wait 'section#estimate-the-load [data-testid=answer-locked]'`. The Instructor's answer is withheld.
- **Draft.** Type without sending, then reload. Run `verify as $RUN 1011 fill 'section#estimate-the-load [name=sentence]' "A loan is confirmed in at most 5 seconds"` then `verify as $RUN 1011 reload`, `verify as $RUN 1011 wait 'section#estimate-the-load [name=sentence]'` and `verify as $RUN 1011 get value 'section#estimate-the-load [name=sentence]'`. The text is still there.
- **Answer.** Run `verify as $RUN 1011 fill 'section#estimate-the-load [name=step-1]' "One loan every 6 seconds"` then `verify click $RUN 1011 'section#estimate-the-load' button "Send my answer"` and `verify as $RUN 1011 wait 'section#estimate-the-load [data-testid=answer]'`. The answer shows, about Lendly.
- **New version.** Run `verify as $RUN 1011 fill 'section#estimate-the-load [name=step-1]' "One loan every 6 seconds, busy a third of the time"` then `verify click $RUN 1011 'section#estimate-the-load' button "Send my new version"` and `verify as $RUN 1011 wait --text "Version 2 sent"`.
- **Drawing.** Run `verify draw $RUN 1011 redraw Borrow "Loan API" Queue Catalogue` then `verify click $RUN 1011 'section#redraw' button "Send my drawing"` and `verify as $RUN 1011 wait 'section#redraw [data-testid=reference-drawing] .tl-shape'`. The Instructor's drawing shows, with 3 check points to tick.
- **Proof.** Run `verify as $RUN 1011 scrollintoview 'section#redraw [data-testid=reference-drawing]'` then `verify shoot $RUN 1011 path-drawing`.
- **Second view.** Reload. Run `verify as $RUN 1011 reload` then `verify as $RUN 1011 wait 'section#redraw [data-testid=reference-drawing]'` and `verify as $RUN 1011 wait '[data-testid=path-redraw][data-finished=true]'`. The Sends come back from the Store, and the bar marks the Step finished.
- **Competency Check.** Run `verify signin $RUN 1032` then `verify as $RUN 1032 open /competencies/C2`, `verify as $RUN 1032 wait 'section#predict-the-pipeline [role=radiogroup]'`, `verify as $RUN 1032 check 'input[name=predict-the-pipeline-change-1-fails][value=lint]'`, `verify as $RUN 1032 check 'input[name=predict-the-pipeline-change-1-merges][value=no]'`, `verify as $RUN 1032 check 'input[name=predict-the-pipeline-change-2-fails][value=test]'`, `verify as $RUN 1032 check 'input[name=predict-the-pipeline-change-2-merges][value=yes]'`, `verify click $RUN 1032 'section#predict-the-pipeline' button "Send my answer"` and `verify as $RUN 1032 wait 'section#predict-the-pipeline [data-testid=answer][data-verdict=wrong]'`. For Cedar, `test` is marked wrong and `deploy` correct.
- **Proof of the Check.** Run `verify as $RUN 1032 scrollintoview 'section#predict-the-pipeline [role=radiogroup]'` then `verify shoot $RUN 1032 path-check`. The Step says it keeps the first answer, and has no `Send` button left.

## Gotchas

- Several Steps have a `Send my answer` button: always click inside the Step's `section#<id>`.
- `verify draw` starts each box from an empty canvas position. Draw once per Step, or the shapes overlap.
- The canvas tools' names follow the machine's language (`Rectangle — R`, `Flèche — A`): never use them as handles.
- `Get a license for production` on a canvas is tldraw's watermark without a licence key, as expected here.
- The correct options differ by Group: the picks above are wrong for Cedar on purpose, and partly right for Willow.
