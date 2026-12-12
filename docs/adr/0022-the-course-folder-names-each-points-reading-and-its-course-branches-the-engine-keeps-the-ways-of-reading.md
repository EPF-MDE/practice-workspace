# The Course folder names each point's reading and its course branches; the Engine keeps the ways of reading

The Engine holds no Course (ADR-0001), yet the Repository reading still holds one Course's values in its code: the prefix of its course branches, its Fallback Branches, which of its points are looked for or cannot be seen, and the name of one of its tools. **So the Engine keeps the ways of reading, and the Course folder says which point uses which and which branches are the Course's: nothing in the Repository reading names a Course's point, branch or tool.**

Decided on 12 December 2026 in [#35](https://github.com/EPF-MDE/practice-workspace/issues/35#issuecomment-7656449486), and **not built yet**: until it is, the code holds those values, and neither `reading=` nor the settings below exist.

## On each point

`reading=` on a `::: point` block names one reading the Engine provides, with its parameters on the same line, such as `reading=job-present job=architecture`. Every parameter of a reading is mandatory.

| Reading              | Looks for                                                                |
| -------------------- | ------------------------------------------------------------------------ |
| `job-present`        | a workflow on the default branch with the named job                      |
| `red-then-green`     | a pull request with a failed run, then a green one                       |
| `merge-rule`         | a ruleset or branch protection on the default branch                     |
| `deploy-after-tests` | the last runs, and what the deploy job needs                             |
| `environments`       | the deployments to the named environments                                |
| `error-identity`     | the Student's lines that send errors to the named tool with who met them |
| `fix-in-production`  | a merged fix that is in the last production deployment                   |
| `declared-link`      | nothing more than the link check below                                   |

- **There is no `reading=none`.** A point with no check of its own carries `declared-link`. This amends [#154's decision](https://github.com/EPF-MDE/practice-workspace/issues/154#issuecomment-7655398260), which had `none` for a point whose proof no program can see.
- **The link check runs on every point the Student declares at the top level, whatever its reading**: whether the link exists, is on the Evidence Project, is the Student's own work and dates from before the Reading Day. It does not judge the content. A link the Engine cannot read shows "not verified", never "invalid".
- **A reading gives facts, never a verdict**, and says what it does not see.

## In `course.toml`

- **Per Group, beside `upstream`: the prefix of the course branches and the ordered list of the Fallback Branches.** The list is ordered because the reading relies on that order: ADR-0009 stands, and only its values move. Both are optional: without them the reading compares with the upstream's default branch only, and an Evidence Project built on the upstream stays readable.
- **Per Competency: whether the files the Student changed are shown**, as information tied to no point.

## What follows

- **No table ties a branch to a point.** A fact is received from the course when its file or code comes unchanged from a course branch, workflow runs included.
- **The sentence that names one Course's tool becomes one neutral sentence for every Course**, followed by the point's proof.
- **`verify` refuses** a missing or unknown `reading=`, an unknown, missing or empty parameter, and a Fallback Branch that does not start with the prefix. It does not call GitHub, so it does not say whether a branch exists.
- **The tests' recordings stay as they are** (ADR-0012): the tests pass their branch names as settings. The Demo course gets fictional names.

## Left to the spec

The exact names of the parameters and settings, and the version of the stored readings, whose list of points is closed today. The spec is the one [#153](https://github.com/EPF-MDE/practice-workspace/issues/153) leads to.
