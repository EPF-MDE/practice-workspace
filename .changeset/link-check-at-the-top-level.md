---
"practice-workspace": patch
---

The Evidence panel checks the link a Student gives for each point they rate at the top level: whether it exists, is on their Evidence Project, is their own work and dates from before the Reading Day. Each shows as verified or "not verified", never "invalid", beside the point at the closing step. The check refuses nothing, changes no level and stores nothing: it is worked out from the latest Self-assessment each time the panel is read. A link that is not on the Evidence Project, or one the Engine cannot read, is never opened.

**For a Course:** the Evidence panel's API gains `link_checks`, one per point rated at the top level with a link. Nothing to do: the check reads GitHub with the Instance's GitHub App, as the Repository reading already does. Its own work is a file or commit whose last commit is the Student's and, for a file or a folder, whose content differs from the same file or folder on the Course's branches (`course_branch_prefix`, or the upstream's default branch).
