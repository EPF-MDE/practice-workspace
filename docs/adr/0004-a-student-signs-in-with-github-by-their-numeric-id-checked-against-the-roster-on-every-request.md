# A Student signs in with GitHub by their numeric id, checked against the Roster on every request

A GitHub login can be renamed, and once freed it can be taken by someone else. The Practice workspace must hold no more of a Student's GitHub access than it needs, and the Instructor must be able to add or shut out a Student during a Course without touching the running Instance. **So a Student is matched on their numeric GitHub id, never on their login; the session cookie holds that id alone; no Student's token is kept once sign-in has read who they are; and every request finds the Student on the current Roster again.**

- **The Roster is `roster.csv` on the Instance's data branch**, re-read at most every five minutes, so the Instructor adds a Student by pushing to it, and removing a row signs that Student out at their next request.
- **A renamed account still gets in**; someone who took over a login on the Roster does not. `backend/tests/test_sign_in.py` guards it.
- **The session is rolling**: each request that finds the Student on the Roster signs the cookie again, and the session ends only after sixty days without one, read from the injected clock. A fixed lifetime counted from sign-in signed a Student out in the middle of a Course whose Reading Day fell later. Working the lifetime out from the Reading Day was rejected: every restart would shorten the sessions already signed in, and a Reading Day moved after sign-in would leave them holding the old one.

## Amended: one key opens two routes, to a program and not to a person

On the day of the Eval, Claude Code on the Instructor's machine proposes the levels. It is a program that runs for hours with no browser, so it cannot sign in with GitHub. Giving it the Instructor's session would give it, and whoever copies it, the Bands, the Desk notes and the Group sessions. **So a second way in exists beside the sign-in: a key, the Instance setting `WORKSPACE_PROPOSALS_KEY`, sent in the `Authorization: Bearer` header, that opens two routes and nothing else: the one that takes the next batch of Eval answers, and the one that hands back its reply.**

- **The two ways in never overlap.** The key opens no route of a Student or of the Instructor, and no session, the Instructor's included, opens the two routes. `backend/tests/test_proposals_key.py` guards both, on every route of the API.
- **It names nobody**, so it is not looked up on the Roster. The Instance names nobody in a batch either: no name, login or id, and no Reading Day level. A Student's own answer or link can still hold a name. Whoever steals the key reads Eval answers and can propose levels, which decide nothing.
- **With no key set, or with another Proposer, the two routes answer 404**, as if they did not exist. With one, a missing or wrong key gets 401, compared in constant time.
- **It has no expiry, no rotation and no second factor.** To change it, change the setting and restart the Instance. Each Instance has its own, so that a rehearsal on staging cannot write to the real Eval.
- **The two routes are left out of the API schema**, since the front end never calls them.
