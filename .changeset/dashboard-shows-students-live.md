---
"practice-workspace": patch
---

The Instructor's page shows, under each open Group session, one row per Student, refreshed about every 10 seconds: whether they have not started, are answering, wait for the break, have finished or have no question set; their current question and the time spent against the Competency's budget; their total Defocus; and, for each question answered, the level AI proposed against the Reading Day level of the Evidence reading's record (↑ = ↓), "proposal pending" until it arrives, "justified: yes / not yet" for a _justification_ question and "towards the top Band: yes / not yet" for the changed constraint, and the flags. Polling it makes no request to GitHub. An Instance with no AI provider in its settings proposes nothing, so every answer reads "proposal pending" there. The total Defocus adds up the Defocus stored with each answer, so time away during the current question shows once it is sent.

**For a Course:** the API gains `GET /api/instructor/groups/{group}/dashboard`, for the Instructor only. Nothing to do in a Course folder: post each Student's Evidence reading's record with the Engine command before their Group session opens, as opening the Group reads it again.
