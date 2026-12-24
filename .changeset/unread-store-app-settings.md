---
"practice-workspace": patch
---

The Engine drops two settings it never read, `WORKSPACE_STORE_APP_CLIENT_ID` and `WORKSPACE_STORE_APP_CLIENT_SECRET`: nobody signs in through the Store App.

**For a Course:** remove them from the Instance's settings if they are there. An Instance that still has them starts and runs as before.
