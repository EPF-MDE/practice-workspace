---
"practice-workspace": patch
_:
  pr: 244
---

A release no longer reruns the full check before it builds: it requires that the tagged commit is on `main`, and refuses a tag on any other commit.
