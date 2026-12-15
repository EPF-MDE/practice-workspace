---
"practice-workspace": patch
---

The `error-identity` reading no longer credits a course branch with code the Student did not keep. When the default branch is built on a course branch whose code sends errors to the named tool with an identity, the Evidence panel shows the point as received from that branch only for the files the Student left with that code: not a file they deleted or renamed, nor one where they removed a line that sends the identity. Code the branch added after the commit the Student's branch was built on is no longer counted either. A Student who only edited around that code still receives the point.
