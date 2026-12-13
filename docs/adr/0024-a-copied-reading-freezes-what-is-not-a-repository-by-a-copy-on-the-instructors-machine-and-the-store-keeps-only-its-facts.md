# A copied reading freezes what is not a repository by a copy on the Instructor's machine, and the Store keeps only its facts

A Student may give any link as evidence: a shared folder, a video, a site. The Engine reads repositories only, and such a link has no commit to read again: its owner can change it or take it down at any time, so what a level was drawn from could be gone by the time someone asks. **So what such a link holds is copied to the Instructor's machine and read there, and the Store keeps a copied reading of it: the Student, the link, the date of the copy, the Competencies it is read for, each file's path and SHA-256 hash, and the facts found, each with its file, and its minute in a video or a sound. The copied files, their transcripts and their frames never leave the machine.**

- **The hash ties the facts to the copy.** While the copy exists, anyone holding it can show that a file is the one the facts came from. Once the grades are final the copies are deleted, and the facts, the hashes and the date stay.
- **Never written over, rather than frozen.** Each post is a new file on the data branch, `copied-readings/<login>/<link>-<date of the copy>-<number>.json`, where `<link>` is the start of the link's SHA-256 and `<number>` counts the posts for that link. A later post never takes the name of an earlier one, and the Store asks GitHub to create the file, never to update it. So a path names one exact copied reading for good, with no frozen copy and no commit to keep, unlike a Repository reading, whose file the batch writes over (ADR-0023). Posting needs to know nothing of the records.
- **The latest copy of a link is the current one**, and of two posts of the same copy, the later. The file's name says both, so listing one folder is enough to find it.
- **A path stays inside the copy.** One that is absolute or climbs out is refused: it would say something of the Instructor's machine, and nothing of the Student's work.

## Considered options

- **Storing the files themselves on the data branch.** They would be frozen where the rest is, but a Student's video, with their voice and face, would stay in a Git history that nobody can easily clean. Rejected.
- **Keeping the link and reading it again when needed.** Nothing says it still shows what was read. Rejected.
- **One file per Student and link, frozen when a record rests on it, as a Repository reading is.** It needs a second copy and a rule tying posts to records, where never writing over gives the same promise with neither. Rejected.
- **A comment on the Student's issue, as every Send is.** The list of files and the facts of a long video can exceed the 63,000 characters one entry holds (ADR-0005). Rejected.
