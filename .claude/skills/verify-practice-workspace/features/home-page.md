# Home page and Evidence panel

The Home page lists the three Competencies with what the Student has sent for each, opens one at a time, and shows in its Evidence panel what the Reading Day would find on their Evidence Project.

## Sub-features

- `home-list` shows C1, C2 and C3, with one open.
- `home-panel` sums the Repository reading up by point.
- `home-panel-detail` leads to the closing step, point by point.
- `home-question` sends the Instructor a question about work that does not show.

## How to get to it (user POV)

- Sign in as a Student.
- Choose `Home page` at the top of a Path, or `Back to the home page`.

## Driving it with verify

Preconditions: the baseline. `1041` has sent nothing.

- **Open.** Run `verify signin $RUN 1041` then `verify as $RUN 1041 wait '[data-testid=evidence-panel-project]'`. C1 is open, and all three say `Nothing sent yet`.
- **Another Competency.** Run `verify click $RUN 1041 body button "C2 0:40–1:20 Build a pipeline whose gates each stop one mistake Nothing sent yet"` then `verify as $RUN 1041 wait --text "Found on 1 of 3 points: C2.c."`. C1 closes, and the panel reads `alan-willow/lendly`.
- **Proof.** Run `verify shoot $RUN 1041 home-panel`.
- **Question.** Run `verify click $RUN 1041 '[data-testid=evidence-panel]' button "My work doesn't show here"` then `verify as $RUN 1041 find label "Your question on Close C2" fill "My pull request 4 is missing."`, `verify click $RUN 1041 '[data-testid=evidence-panel]' button "Send my question"` and `verify as $RUN 1041 wait '[data-testid=evidence-panel] [aria-label="Your questions"]'`. The question shows in the list, and the field is empty.
- **Detail, and second view.** Run `verify click $RUN 1041 '[data-testid=evidence-panel]' link "See it point by point, in “Close C2”"` then `verify as $RUN 1041 wait '[data-testid="reading-C2.c"][data-status=found]'`, `verify click $RUN 1041 'section#closing' DisclosureTriangle "Ask the Instructor a question"` and `verify as $RUN 1041 wait --text "My pull request 4 is missing."`. The closing step has the facts found, and the question sent from the Home page.
- **Proof of the detail.** Run `verify as $RUN 1041 scrollintoview '[data-testid="reading-C2.c"]'` then `verify shoot $RUN 1041 home-detail`.

## Gotchas

- A Competency's button is named by its times, its title and its state, so its name changes once something is sent. Take the new one from `snapshot -i`.
- The readings are recorded files in `backend/tests/fixtures/repository-readings`. `Refresh` changes the time of the last check, never the facts.
- Only `1041` has facts found on C2; the others mostly show `Nothing found yet`.
