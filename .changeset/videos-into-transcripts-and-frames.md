---
"practice-workspace": patch
---

The `feedback-letter` plugin copies, on the Instructor's machine, what the Students gave to read that is not a repository the Practice workspace reads: its new `copy-evidence` skill lists each Student's links, copies them with the list of their files and their hashes, reports those that do not open, and deletes every copy once the Instructor approves. A script turns the videos and sounds into transcripts and frames. The plugin's README says how to run the skill, install the script's tools and start it.

**For a Course:** move the plugin's tag to this version. On the Instructor's machine, install `ffmpeg`, `whisper-cpp` and the two model files the README names before the first run.
