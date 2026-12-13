---
"practice-workspace": patch
---

`python -m app read-repositories`, beside `verify`, reads every Evidence Project of the Roster that is a GitHub repository, and replaces `python -m app.repository_reading.batch`. It tries a server error or a dropped connection again after 2, 10 and 30 seconds, waits out GitHub's rate limit and says until when, and stores each reading as soon as it is made. A repository that still fails is named, the others go on, and the exit code is 1. After the Reading Day, a run skips what was read since, so an interrupted run is simply run again.

After the Reading Day, the Evidence panel shows the stored reading only: a Student can no longer refresh it, and the panel says so in place of its "Refresh" button. Before, a refresh could replace the Instructor's reading with one of later commits.

**For a Course:** replace `python -m app.repository_reading.batch` with `python -m app read-repositories` in your notes and scripts: the old form is gone, the options, settings and keys are the same. Run it after the Reading Day, until it exits with 0: an Instance then reads no repository by itself, so a Student whose repository was never read sees that it has not been read yet. `--only ada,grace` reads the named Students again, and refuses by name a login that is not on the Roster, or a Student whose Evidence reading record is already in the Store. Nothing stored changes.
