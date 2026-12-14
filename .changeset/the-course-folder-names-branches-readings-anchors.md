---
"practice-workspace": patch
---

The Course folder now says which branches are the Course's, which reading each point uses, and the Instructor's Banding Anchors. `verify` and an Instance's start check them. The Repository reading takes its course branches and Fallback Branches from the Course folder and holds none in its code. When a fact comes from a course branch, the Evidence panel names that branch, such as "the course's branch `course-2026-fallback-ci`". The two facts that only the Clean Bench and PostHog Fallback Branches gave are no longer written. Stored readings read as before.

**For a Course:** a Course folder that worked before is refused, by `verify` and at the Instance's start, until each of its points names its reading. Every problem is listed at once, with its Competency and point.

- **Branches, per Group, in `course.toml`, beside `upstream`** (both optional):

  ```toml
  [[groups]]
  name = "Willow"
  block = "willow"
  upstream = "example-course/lendly"
  course_branch_prefix = "course-2026"
  fallback_branches = [
    "course-2026",
    "course-2026-fallback-clean-bench",
    "course-2026-fallback-ci",
    "course-2026-fallback-ready-to-deploy",
    "course-2026-fallback-posthog",
  ]
  ```

  These keep what the Engine did until now. Every branch starting with `course_branch_prefix` is a course branch. `fallback_branches` is ordered, the first being the one the others are built on; it needs `course_branch_prefix` and `upstream`, and each of its branches starts with the prefix. Without the two settings, only the upstream's default branch is a course branch.

- **A reading on each `::: point`**, inside its braces, with every parameter it takes. To keep what the Engine reads today:

  | Point | Its line                                                                         |
  | ----- | -------------------------------------------------------------------------------- |
  | C2.a  | `::: point {#C2.a band=… reading=job-present job=architecture}`                  |
  | C2.b  | `::: point {#C2.b band=… reading=red-then-green}`                                |
  | C2.c  | `::: point {#C2.c band=… reading=merge-rule}`                                    |
  | C2.d  | `::: point {#C2.d band=… reading=deploy-after-tests deploy=deploy tests=test}`   |
  | C2.e  | `::: point {#C2.e band=… reading=environments environments=staging\|production}` |
  | C3.b  | `::: point {#C3.b band=… reading=error-identity tool=posthog}`                   |
  | C3.e  | `::: point {#C3.e band=… reading=fix-in-production environment=production}`      |
  | other | `reading=declared-link`, on every other point, C1's included                     |

  Until the readings are built, the Repository reading still looks on each point for what it looked for before. `verify` also refuses a point with no `::: proof` block. It refuses a Competency with points that does not have exactly one Basic point, at least one Solid point and exactly one Outstanding point.

- **`show_changed_files`, per Competency** (`[competencies.C1]`, `show_changed_files = true`): whether the files the Student changed are shown, false by default. Set it on C1, whose changed files the Evidence panel shows today. It takes effect once the readings are built.

- **A Banding Anchor**, optional, in an `::: instructor` block inside its `::: point`, which an Instance never loads nor serves:

  ```text
  ::: instructor
  ::: model-answer {level=understand}
  …one for each level of the Scale except the lowest…
  :::

  ::: near-misses
  …
  :::

  ::: follow-up
  …the question to ask…
  :::

  ::: variant {group=Willow}
  …optional: what this Group's answer adds…
  :::
  :::
  ```

  `verify` reports a point with no Banding Anchor, each part one lacks and a variant for no Group of the Course, and still succeeds. These blocks are refused outside an `::: instructor` block.
