# Sign-in

Sign-in brings a Student of the Roster to their Home page and the Instructor to the Group sessions, tells anyone else whom to ask, and is undone by signing out.

## Sub-features

- `signin-page` says what is stored, where, and who reads it.
- `signin-student` opens the Home page with the Student's name and Group.
- `signin-refused` tells someone not on the Roster to ask the Instructor.
- `signin-instructor` opens the Group sessions.
- `signin-guard` keeps a Student out of the Group sessions.
- `signout` returns to the sign-in page, and the pages need a sign-in again.

## How to get to it (user POV)

- Open any page while signed out: it leads to `/sign-in`.
- Choose `Sign in with GitHub` on that page.
- Choose `Sign out` on the Home page or the Group sessions.

## Driving it with verify

Preconditions: the baseline.

- **Signed out.** Open the Home page. Run `verify as $RUN 1021 open /` then `verify as $RUN 1021 wait --url "**/sign-in"` and `verify as $RUN 1021 wait --text "only the Instructor reads"`. The page says where the data goes.
- **Student.** Sign in as Ida Rhodes. Run `verify signin $RUN 1021` then `verify as $RUN 1021 wait --text "Ida Rhodes, your Group is Willow."`. The Home page names the Student and their Group.
- **Still signed in.** Reload. Run `verify as $RUN 1021 reload` then `verify as $RUN 1021 wait --text "Ida Rhodes"`. The Home page comes back.
- **Guard.** Open the Instructor's page as a Student. Run `verify as $RUN 1021 open /instructor` then `verify as $RUN 1021 wait --text "Only the Instructor opens the Group sessions."`. No Group shows.
- **Proof.** Run `verify shoot $RUN 1021 sign-in-guard`. The text file names the page and the refusal.
- **Sign out.** Run `verify as $RUN 1021 open /` then `verify as $RUN 1021 wait '[data-testid=group]'`, `verify click $RUN 1021 body button "Sign out"` and `verify as $RUN 1021 wait --url "**/sign-in"`. Open the Home page again with `verify as $RUN 1021 open /` and `verify as $RUN 1021 wait --url "**/sign-in"`: it still asks to sign in.
- **Refused.** Sign in as someone not on the Roster. Run `verify signin $RUN 999` then `verify as $RUN 999 wait --url "**/not-on-the-list"` and `verify as $RUN 999 wait --text "user-999"`. The page gives the login to pass on to the Instructor.

## Gotchas

- `verify signin` goes straight to the fake sign-in. A click on `Sign in with GitHub` leads to a JSON message asking for `?github_id=`: that is the fake, not a bug. The real GitHub sign-in cannot be verified here.
- The Instructor's sign-in is driven in [group-sessions.md](./group-sessions.md).
