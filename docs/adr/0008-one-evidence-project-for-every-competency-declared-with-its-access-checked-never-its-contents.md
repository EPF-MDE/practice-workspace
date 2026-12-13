# One Evidence Project for every Competency, declared with its access checked, never its contents

A Student may put their evidence in another repository than the one the Roster names, until the Reading Day. As they declare it, they need to know whether the Reading Day will be able to read it. Reading its contents at that point would read a repository the Student has not yet agreed to show, and GitLab gives the Practice workspace no way to check. **So a Student declares one Evidence Project for every Competency, and a declaration checks access only, never contents: a GitHub repository is readable when it is public or when the Student Connector (ADR-0003) is installed on it, and a GitLab project gets no check, only the instruction to give the Instructor Reporter access. Each Evidence panel checks that access again on every reading**, since the Student Connector may have been installed since.

- **The access check never requests `/contents`.** It asks GitHub whether the App is installed on the repository, then whether the repository is public.
- **An access it could not check reads as not readable yet**, never as readable.

## Amended: what is read when a Student declares nothing

This decision first assumed that the Roster names a repository for every Student. A Course without such repositories cannot name one, so **the Course folder's settings say what is read when a Student declares no Evidence Project, in `read_when_none_declared`**:

- **`roster`**: the repository the Roster names for them, as above. The Roster must name one on every row, and a declaration of that same repository reads as no change.
- **`nothing`**: there is none. The Roster names no Evidence Project, and a Student's Evidence Project is only the one they declare. Until they do, nothing is read: their Evidence panel asks them to declare it, and the Reading Day's batch lists them as not declared. Withdrawing a declaration takes them back to nothing.

## Amended: one Evidence Project per Competency

The decision above held one Evidence Project per Student for every Competency. Students of a course running the Engine were told they could put each Competency's evidence in its own repository, and found during a rehearsal of the course (December 2026) that declaring one in C2's panel replaced C1's too. **So a Student declares, sees and changes their Evidence Project per Competency.** For a Student and a Competency C, the Evidence Project is, in this order:

1. the latest declaration for C, unless withdrawn for C since;
2. else the latest declaration for every Competency: every one sent before this amendment, as a `declaration` entry whose `competency` is `null`, or as the `declaration` of an Evidence Plan entry;
3. else the one `read_when_none_declared` gives: the Roster's, or nothing.

- **No stored entry is rewritten.** A Send is never rewritten (ADR-0005), and a person may point at the comment that holds one, so every declaration sent before keeps its meaning for every Competency until the Student declares one for a given Competency. Withdrawing C's declaration takes C back to step 2.
- **A declaration and a withdrawal carry their Competency in the entry's `competency` field**, with the same payload as before (ADR-0016). Nothing new writes one for every Competency.
- **The closing step stays one Send** (ADR-0011). An Evidence Plan entry that declares a project for its Competency says so with `declared_for_this_competency: true`; one without it was sent before and declares for every Competency. Writing the closing step's declaration as a separate `declaration` entry was rejected: it would make the closing step two writes, one landing without the other.
- **A declaration for every Competency is withdrawn for none.** The panel shows it with the Competency it is read for, but its withdraw control is hidden and the API refuses it: withdrawing it for C would change nothing C reads. The Student declares another for C instead.
- **Repository readings are kept per Student and repository**, in `repository-readings/<login>/<owner>/<repository>.json`, so the readings of a Student's two projects are both kept and neither invalidates the other. A reading kept before in `repository-readings/<login>.json` is still served for the repository it read.

## Amended: any link is an Evidence Project

The decision above took only a repository on GitHub or GitLab. Evidence is not always in a repository: a dashboard, a pipeline run or an interview shows better in a video or a shared folder, and a Student had to move it into a repository for the form to take it. **So an Evidence Project is whatever a Student gives to read, its access is checked only for a GitHub repository, and no declaration is refused for its host.**

- **An `https` address that names no repository on GitHub or GitLab is another link**: a gist, a GitHub profile, a self-hosted forge, a shared folder, a video, a site. It is stored with the host `other` and no repository. Only an address that is not `https`, names no host, or carries a user name or a password is refused, by the same rule as the link of a point at the top level.
- **The Instance never opens another link**, not even to check its access. The address is the Student's to choose, so requesting it would let anyone on the Roster make the server call any host, and an answer to the server would not say what the Instructor can open. The Evidence panel says that access cannot be checked, and advises trying the link in a private window.
- **Nothing found on another link is not a zero.** The Evidence panel gives every point of the Competency as not read here, to be read on the Reading Day, and the batch names the link among those it does not read, as it does a GitLab project.
