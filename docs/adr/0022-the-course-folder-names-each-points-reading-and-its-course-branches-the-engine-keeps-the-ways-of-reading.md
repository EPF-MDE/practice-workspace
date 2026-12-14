# The Course folder names each point's reading and its course branches; the Engine keeps the ways of reading

The Engine holds no Course (ADR-0001), yet the Repository reading still holds one Course's values in its code: the prefix of its course branches, its Fallback Branches, which of its points are looked for or cannot be seen, and the name of one of its tools. **So the Engine keeps the ways of reading, and the Course folder says which point uses which and which branches are the Course's: nothing in the Repository reading names a Course's point, branch or tool.**

Decided on 12 December 2026 in [#35](https://github.com/EPF-MDE/practice-workspace/issues/35#issuecomment-7656449486). **What is built**: the Course folder names each point's reading and the course branches, `verify` and an Instance's start refuse what is below, the Repository reading takes its course branches and Fallback Branches from the settings and holds none in its code, and the link check below runs in the Evidence panel. **Not built yet** ([#313](https://github.com/EPF-MDE/practice-workspace/issues/313)): the readings themselves. Until then, the Repository reading still looks on each point for what it looked for before, whatever `reading=` names.

## On each point

`reading=` on a `::: point` block names one reading the Engine provides, with its parameters in the same braces, such as `::: point {#C2.a band=Basic reading=job-present job=architecture}`. Every parameter of a reading is mandatory, and none is empty.

| Reading              | Parameters                                                    | Looks for                                                                |
| -------------------- | ------------------------------------------------------------- | ------------------------------------------------------------------------ |
| `job-present`        | `job`: the job's name                                         | a workflow on the default branch with the named job                      |
| `red-then-green`     | none                                                          | a pull request with a failed run, then a green one                       |
| `merge-rule`         | none                                                          | a ruleset or branch protection on the default branch                     |
| `deploy-after-tests` | `deploy`: the deploy job's name; `tests`: the test job's name | the last runs, and what the deploy job needs                             |
| `environments`       | `environments`: the names, separated by `\|`                  | the deployments to the named environments                                |
| `error-identity`     | `tool`: the tool's name, as it shows in the code              | the Student's lines that send errors to the named tool with who met them |
| `fix-in-production`  | `environment`: the production environment's name              | a merged fix that is in the last production deployment                   |
| `declared-link`      | none                                                          | nothing more than the link check below                                   |

- **There is no `reading=none`.** A point with no check of its own carries `declared-link`. This amends [#154's decision](https://github.com/EPF-MDE/practice-workspace/issues/154#issuecomment-7655398260), which had `none` for a point whose proof no program can see.
- **The link check runs on every point the Student declares at the top level, whatever its reading**: whether the link exists, is on the Evidence Project, is the Student's own work and dates from before the Reading Day. It does not judge the content. A link the Engine cannot read shows "not verified", never "invalid".
- **A reading gives facts, never a verdict**, and says what it does not see.

## In `course.toml`

- **Per Group, beside `upstream`: `course_branch_prefix`, the prefix of the course branches, and `fallback_branches`, the ordered list of the Fallback Branches**, the first being the one the others are built on. The list is ordered because the reading relies on that order: ADR-0009 stands, and only its values move. Both are optional: without them the reading compares with the upstream's default branch only, and an Evidence Project built on the upstream stays readable.
- **Per Competency: `show_changed_files`, whether the files the Student changed are shown**, as information tied to no point, false by default. It is read once the readings are built ([#313](https://github.com/EPF-MDE/practice-workspace/issues/313)).

## What follows

- **No table ties a branch to a point.** A fact is received from the course when its file or code comes unchanged from a course branch, workflow runs included.
- **The sentence that names one Course's tool becomes one neutral sentence for every Course**, followed by the point's proof.
- **`verify` refuses** a missing or unknown `reading=`, an unknown, missing or empty parameter, a point with no proof, a Competency without exactly one Basic point, at least one Solid point and exactly one Outstanding point, `fallback_branches` without `course_branch_prefix` or `upstream`, and a Fallback Branch that does not start with the prefix, each problem at once and naming the Competency and the point. An Instance refuses to start on the same. It does not call GitHub, so it does not say whether a branch exists. A Competency with no point at all is not refused: it has nothing to read.
- **The tests' recordings stay as they are** (ADR-0012): the tests pass their branch names as settings. The Demo course gets fictional names.

## Left to the spec

The version of the stored readings, whose list of points is closed today, comes with the readings ([#313](https://github.com/EPF-MDE/practice-workspace/issues/313)). The spec is the one [#153](https://github.com/EPF-MDE/practice-workspace/issues/153) leads to.
