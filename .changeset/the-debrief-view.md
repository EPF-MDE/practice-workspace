---
"practice-workspace": patch
---

The Dashboard's Debrief links to the Debrief view, a page to project to a Group: for each point, grouped by Competency, its statement and how many Students are at each level of the Scale, with no name. A point with fewer than 3 Students with a level shows that it has too few, and the page says the levels are proposed by AI, not yet validated.

**For a Course:** a new Instructor-only API, `GET /api/instructor/groups/{group}/debrief`, answers the Debrief view, and 409 until the Debrief is due. Nothing to set up: it reads the Proposals already stored.
