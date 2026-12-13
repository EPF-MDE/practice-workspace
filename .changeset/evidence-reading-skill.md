---
"practice-workspace": patch
---

The `feedback-letter` plugin has a second skill, `/feedback-letter:evidence-reading`, for the Instructor just after the Reading Day: it proposes a Reading Day level for each point and a Provisional Band for each Competency, for the whole Roster or the Students named, and posts them as each Student's Evidence reading record. Later it shows the proposals and records the Instructor's validation or corrections as a new record.

**For a Course:** move the plugin's tag to this version, and keep a checkout of the Engine at this version too: the skill posts with `python -m app.posting records`. Run the Repository reading's batch after the Reading Day first. A Student whose Evidence Project is not a GitHub repository gets no record yet, and the report names them.
