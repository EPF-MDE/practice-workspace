# From a Student's copy to facts

What can be seen in the copied files, whose work it is and what ties it to the Student. You say what is there, never whether it is enough: no level, no Band, no "this proves". The `evidence-reading` skill compares the facts with the proofs later, and sees nothing of the copy but them.

## What there is to read

For each link, `copies/<GitHub id>-<login>/<name>/` is its copy and `<name>.json` beside it the list: `link`, `copied_at`, `files`, `left_out`, `dates_checked`. A file's `path` is relative to that copy. Read every file on the list:

- **A text, a page, a PDF, an image**: with Read. An office document: its text, with `unzip -p`.
- **A video or a sound**: never itself, but its folder `transcripts/<GitHub id>-<login>/<name>/<path>/`: `<stem>.srt`, the words with their times; `<stem>_0412.jpg`, the screen at 4 min 12 s; and, when there is one, `<stem>.unreadable.txt`. No such folder: the file is **waiting**; leave it and read the rest.
- **`git-log.txt`**: whose commits the files come from.

`<stem>.unreadable.txt` names spans where the words were not really heard. Rest no fact on what is said in one, even when the transcript reads well there, and put each span in `unreadable`.

## The facts

`readings/points.md` gives each point's statement and `proof`; one with no Group named is every Group's. Write a fact under each point of the Student's Group whose `proof` it bears on, the point its link was given for or another. A fact that bears on none is left out.

- **`seen`**: what is on the screen, on the page or said, precise enough that a reader without the file can compare it with the `proof`. What is missing stays out. Quote a short passage when the words matter. End with the date the work carries, when the file shows one; when it shows none, end with "Date not known." if `dates_checked` is false, and say nothing of the date if it is true.
- **`file`**: its `path` on the list: the video, not its transcript or a frame.
- **`minute`**: for a video or a sound, the whole minutes at which it starts: 12 for `00:12:40`. Left out for any other file.
- **`credited_to`**: whose work it is: `student`, only when something in `tied_by` holds; someone else's name or login when the file says it is theirs; `unknown` when nothing ties it to anyone. A folder being theirs ties nothing, nor does an unsigned "I" in a text.
- **`tied_by`**: all that holds, or an empty list: `voice`, they explain the work in their own voice, as their own; `account`, their account or name is on the screen or in the file as the one who did it; `commits`, the history shows their commits made it.

## The file to write

One per link, `readings/facts/<login>/<name>.json`:

```json
{
  "copied_at": "<as on the list>",
  "competencies": ["C1"],
  "facts": [
    {"point": "C1.a", "file": "demo/talk.mp4", "minute": 12, "seen": "…", "credited_to": "student", "tied_by": ["voice"]}
  ],
  "waiting": [],
  "unreadable": ["demo/talk.mp4: 00:03:10 --> 00:03:40"],
  "not_read": ["plan.key: no tool here opens it"]
}
```

- `competencies`: those the link was given for, through a declaration or a point, and that of every fact's point. A link given for every Competency has them all.
- `waiting`, `unreadable`, `not_read`: for the report only; the Store does not keep them.

When the file is already there with the same `copied_at`, keep its facts and read only what it calls `waiting`. With another `copied_at`, the copy has changed: write it again from nothing.

Done when every file on every list is read, or is in `waiting` or `not_read`. A file read that gave no fact is named nowhere; a link with no fact still has its JSON, with `facts` empty.
