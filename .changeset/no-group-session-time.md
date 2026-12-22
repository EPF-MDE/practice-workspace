---
"practice-workspace": patch
---

`eval.toml` no longer gives a time per Group. The Instructor already opens each Group's session by hand, and the time was only displayed, so a Course whose school sets which Group comes when had to invent it. A Student whose session is not open reads the Eval's date, and that the Instructor opens the session.

**For a Course:** remove `session` from every `[[groups]]` of `eval.toml`, in the same change as the new version: `verify`, and an Instance at start, refuse a Course folder that still has one. In the API, `eval_day` ("20 April 2099") replaces `opens_at` in `GET /api/eval/session` and `GET /api/instructor/groups`.
