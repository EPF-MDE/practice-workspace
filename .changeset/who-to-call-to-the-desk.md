---
"practice-workspace": patch
---

During the Eval, the Instructor's Dashboard opens on a Call list: the Students to call to the desk, most urgent first, each with why, the point and the question to ask. A Student is called when they have no question set, or for a proposal that is strong after a long Defocus, borderline, "not yet" on a justification, or below the Reading Day level. A desk note settles its answer. The table of every Student is one click below. A Student's detail now reads each answer against one criterion, the level its question aims at, with AI's proposal on the side it falls on; the whole question, the other levels, the Defocus and the follow-up open on one click.

**For a Course:** `GET /api/instructor/groups/{group}/dashboard` gains `call_list`, with `to_call` and `at_the_desk`. In `GET /api/instructor/groups/{group}/students/{github_id}`, each answer gains `criterion`, `proposal` and `against_criterion`. The criterion comes from `[question_types]` in `eval.toml` and from each point's Band, so there is nothing to do.
