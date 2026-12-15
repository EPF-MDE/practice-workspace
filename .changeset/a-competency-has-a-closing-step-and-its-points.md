---
"practice-workspace": patch
---

`verify`, and an Instance at start, now refuse a Competency with no closing step, and a Competency with no point at all, like one without exactly one Basic point, at least one Solid point and exactly one Outstanding point.

**For a Course:** each Competency's Markdown file needs a step with `kind=closing`, and its points: exactly one Basic, at least one Solid and exactly one Outstanding, each with its `reading=` and a `::: proof`. Run `verify` on your Course folder before you upgrade: an Instance will not start on a Competency that has neither.
