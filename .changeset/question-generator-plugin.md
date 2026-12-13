---
"practice-workspace": patch
---

A new plugin in this repository's Claude Code marketplace, `question-generator`, writes the Eval's question sets. From the Course repository, `/question-generator:question-sets` writes the set of every Student of the Roster, or of the Students named, one subagent per Student, from their Store as of the Reading Day, their Evidence reading record and the Course folder. It checks each set with `python -m app.validator`, posts the sets that pass with `python -m app.posting question-sets`, exports each as Markdown to a folder outside any repository, and reports the Students done, the questions replaced and the Students who failed. A Student whose record is only proposed gets a set, marked so in the report; one with no record gets none, and is named. ADR-0025 records why the questions are generated and checked with no review of the Instructor.

**For a Course:** to use it, install `question-generator@practice-workspace` at this version's tag, keep the Instance and the Engine's checkout on the Instructor's machine at this version or later, and run it once the Evidence reading has proposed its records. Regenerate only before a Group's session opens: a set posted later is not used in it.
