# A Student's first Evidence reading record freezes each reading it rests on in a file of its own, read at its commit

The Evidence reading hands the Eval and the Feedback Letter one record per Student: a Reading Day level for each point, a Provisional Band for each Competency, and the facts they were drawn from. The facts are the Repository readings on the data branch (ADR-0002), one file per Student and repository at `repository-readings/<login>/<repository>.json`. The batch and the Instance's refresh write over that file whenever the repository changes, so a pointer to that path alone shows whatever was read last, not what the levels were drawn from. **So writing a Student's first record copies each reading it rests on, once, to `frozen-readings/<login>/<repository>.json` on the data branch, and the record's Store entry names each copy's path and the commit that wrote it. Every later record of that Student, a validation included, names the same copies.**

- **A path of its own, so no writer of readings touches it.** The batch and the refresh write only under `repository-readings/`. Nothing but a first record writes under `frozen-readings/`.
- **Read at its commit, as a drawing is (ADR-0007).** Even if the copy's path were written again, by a first record that failed after its copy and was sent again, the entry still reads what it was written with. The memory Store keeps the copy in memory and names no commit.
- **The copy is the reading, encoded as the Engine stores readings.** It holds the commit of each branch and pull request it read (`refs`), so what the levels were drawn from can be read again on GitHub.
- **The Store writes the copy and the entry under the Student's lock, the copy first.** A copy with no entry is harmless: nothing points to it, and the next attempt writes it again. The Store checks only that a first record has something to freeze; the command checks, before writing anything for the Student, that each repository they declared has a stored reading, last checked on or after the Reading Day.
- **A proposed record never supersedes a validated one.** The Store refuses it, so no later run of the Evidence reading can undo the Instructor's validation.

## Considered options

- **Pointing to the reading's path at a data-branch commit, with no copy.** One write fewer, but the commit must hold the reading as it was, so the record must be written before any later batch, and the reading cannot be found by its path any more once the next batch moves it on. Rejected.
- **A copy only, read at the branch's tip.** Safe while nothing writes the copy again, but a retried first record could. Rejected for the commit, which costs nothing.
- **Copying the readings into the Store entry.** A reading with every branch's analysis can exceed the 63,000 characters one entry holds (ADR-0005). Rejected.
