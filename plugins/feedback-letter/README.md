# The `feedback-letter` plugin

A Claude Code plugin for the Instructor: it drafts each Student's Feedback Letter from their Store, one subagent per Student, and publishes each letter only once the Instructor approves it in the chat. It builds version 1, the hints sent before the Reading Day, with each Competency's Provisional Band: the Band the Student's Self-assessment gives, as the letter corrects it, which the Eval will confirm or move.

It also copies, just after the Reading Day, what the Students gave to read that is not a repository the Practice workspace reads, and transcribes its videos.

It holds no course. The Course's grid, its rules for the letter and where a letter is published stay in the Instructor's own Course repository, which the plugin reads when it runs from there.

## Install, pinned to a tag

From the Course repository, add this repository's marketplace at a version tag, then install the plugin from it:

```sh
claude plugin marketplace add "https://github.com/EPF-MDE/practice-workspace.git#<tag>"
claude plugin install feedback-letter@practice-workspace
```

To pin it for everyone who opens the Course repository, put the same in its `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "practice-workspace": {
      "source": {
        "source": "github",
        "repo": "EPF-MDE/practice-workspace",
        "ref": "<tag>"
      }
    }
  },
  "enabledPlugins": { "feedback-letter@practice-workspace": true }
}
```

Moving to a later version is changing the tag.

## Run it

```text
/feedback-letter:feedback-letter
```

Give it the Students, or "every Student", and the send date. It needs, in the Course repository, `publisher.json` with its `grid`, the Course folder, and the Course's rules for the letter; and `gh` signed in with read access to the Instance's Store repository.

## Copy what is not in a repository

```text
/feedback-letter:copy-evidence
```

Run it from the Course repository just after the Reading Day, and give it the Students, or "every Student", and a folder for the copies, outside any repository. It copies each shared folder, video, document or page a Student gave, with the list of its files and their hashes beside it, and reports each link that does not open and each Student who gave none. It writes to no Student. Run again for one Student, it leaves the other copies alone.

It needs `gh` signed in with read access to the Instance's Store repository and, for links only you can open or pages to capture, a browser Claude Code can use.

Once the grades are final, ask the same skill to delete the copies: it shows what it will delete and waits for your approval.

## Transcribe videos

[`scripts/transcribe-videos.py`](./scripts/transcribe-videos.py) reads every video and sound in a folder, and in the folders under it, and gives each a transcript and, for a video, frames. It runs on your machine, one file at a time, and sends nothing anywhere: about 20 minutes for an hour of video on an Apple M1.

Install its tools and its two model files once (Python 3.9 or later is needed too):

```sh
brew install ffmpeg whisper-cpp
mkdir -p ~/.cache/whisper.cpp && cd ~/.cache/whisper.cpp
curl -fLO https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin
curl -fLO https://huggingface.co/ggml-org/whisper-vad/resolve/main/ggml-silero-v6.2.0.bin
```

Start it detached, naming the language spoken, then do something else. Keep the output folder outside any repository.

```sh
nohup python3 <plugin>/scripts/transcribe-videos.py --language fr <folder> <output> > transcribe.log 2>&1 &
```

It starts nothing, and names what is missing, when a tool, a model file or disk space is. `--models <folder>` is for model files kept elsewhere. `demo/talk.mp4` gives `<output>/demo/talk.mp4/`, which appears whole or not at all:

- `talk.srt` and `talk.txt`: the transcript, with and without times. Both are empty when nobody speaks.
- `talk_0412.jpg`: the screen at 4 min 12 s, 1280 pixels wide. Frames come from what the speaker points at (known in French and English; in another language, only web addresses count) and from scene changes, at most 30 per hour of video: one for every two minutes started.
- `talk.unreadable.txt`, only when the same words still come three times in a row or more after a second try: the spans not to rely on, which the transcript shows once.

Stopped, it resumes at the next file when started again with the same command. To make one file again, delete its folder first: a file is done once its folder exists, even when the video has changed since. `copy-evidence` does that itself for a video it copies again. The end of the log names each file that failed, and starting again tries those.

## What is in it

```text
plugins/feedback-letter/
├── .claude-plugin/plugin.json
├── agents/letter-drafter.md          # drafts one Student's letter, publishes nothing
├── scripts/
│   ├── copies.py                     # keeps the copies and the lists of their files, and deletes them
│   └── transcribe-videos.py          # transcribes a folder's videos and takes their frames
└── skills/
    ├── copy-evidence/SKILL.md        # copies what is not in a repository, and reports
    └── feedback-letter/
        ├── SKILL.md                  # gathers, starts the drafters, asks approval, publishes
        ├── letter-v1.md              # version 1's shape and entries, and what never goes in a letter
        ├── band-rule.md              # the one rule from the levels of a Competency's points to a Band
        └── reading-the-store.md      # how to read a Student's Sends with gh
```
