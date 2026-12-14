---
"practice-workspace": patch
---

A Defocus around a pause is charged from when the Student left until they are back, less the pause: no more the time before they left, nor the seconds the page takes to notice "Resume". The page sends its heartbeats and Defocus one at a time, in order, so a reload's Defocus is no longer lost to a heartbeat sent beside it.

**For a Course:** the Eval's API changed. `POST /api/eval/defocus` and `POST /api/eval/heartbeat` take a new `seconds_since_back`, how long ago the Student came back, and `seconds` on `/api/eval/defocus` now takes fractions of a second. Nothing to do: the page sends them, and no stored data changes.
