---
"practice-workspace": patch
---

In the Eval, a Student's answer refuses pasted and dropped text and says why, while the link field still accepts a paste. Copying or cutting shows a reminder and still works. What a Student types, the text and the link, survives a reload and a pause.

**For a Course:** the API adds `PUT /api/eval/draft`, which keeps an Eval draft in the Instance's memory and never in the Store, and the current question carries its `draft` and its `question_set_version`, which keys the browser's copy so that a draft left from an earlier Question set never comes back. There is nothing to do.
