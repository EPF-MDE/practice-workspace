---
"practice-workspace": patch
---

A local Instance on fake readings (`WORKSPACE_STORE=memory` with fake sign-in) puts its fake question sets in the Store at once, however many there are, instead of keeping to GitHub's write pace and waiting a minute for each 30 sets before it serves.
