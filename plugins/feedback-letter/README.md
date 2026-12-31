# The `feedback-letter` plugin

A Claude Code plugin for the Instructor: it drafts each Student's Feedback Letter from their Store, one subagent per Student, and publishes each letter only once the Instructor has approved it in the chat, let it rest a night and reread it. It builds three versions:

- **version 1**, the hints sent before the Reading Day, with each Competency's Provisional Band: the Band the Student's Self-assessment gives, as the letter corrects it, which the Eval will confirm or move;
- **version 2**, sent after the Reading Day and before the Eval: the Provisional Bands of the Student's validated Evidence reading record, and what each rests on;
- **version 3**, sent after the Eval: each Competency's final Band and what each point's final level rests on, with one next step per Competency. The skill first proposes each point's final level in the chat, one Student at a time, and the Instructor validates or corrects them; only then is the letter drafted. The final levels are kept nowhere but in the letter.

Each letter is an AI agent's report on the Student's project, which carries the Instructor's own judgement, and says so. It opens on a frame: that an AI agent wrote the report, the day the Instructor approved it and the day they reread it, and which of the three steps this is. Then comes a section of the Instructor's own words, `## <Instructor>'s judgement`, which no agent drafts: the skill asks for it when the Instructor rereads the letter, puts it in word for word, and publishes no letter without it. The rest is the agent's, and never speaks as the Instructor. The Course's rules keep the rest of the opening, and the closing.

Every version of a Student's letter is a revision of their one secret gist, so its link never changes, and each publication is marked by a comment on their issue in the Store, with the version, the date and the link.

It also copies, just after the Reading Day, what the Students gave to read that is not a repository the Practice workspace reads, transcribes its videos, and posts the facts it reads there as Copied readings. Then it proposes the Evidence reading's levels and Provisional Bands, and records the Instructor's validation.

It holds no course. The Course folder, the only source of the letter's points, and the Course's rules for the letter's wording stay in the Instructor's own Course repository, which the plugin reads when it runs from there.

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

Give it the version, the Students, or "every Student", and, for version 1, the send date. It needs, in the Course repository, the Course folder, whose points, in their order and with their statements, are the letter's, and the Course's rules for the letter; and `gh` signed in with the `gist` scope and an account that can comment on the Instance's Store repository. Version 2 also needs each Student's record validated, as below: a Student whose record is only proposed, or who has none, gets no letter, and the summary says why. Version 3 needs the same record, and the Eval's Store entries; for a Student with no validated record, it asks you what to do.

An approved letter is not published yet: it rests in the working folder, whose path the skill gives. After a night, run the skill again with that path. It shows each letter and asks whether anything bothers you; once nothing does, it asks for your judgement, one to three sentences in your own words, and publishes the letter with it. A letter without one goes on resting. A letter resting from before the frame is brought to the new form then, with the same levels, Bands, facts, quotes and links, and the sentences reworded listed.

The first time it meets a Student with no mark, it asks whether a letter was already sent to them, and for its link, so that the next version goes to the same place.

## Copy what is not in a repository

```text
/feedback-letter:copy-evidence
```

Run it from the Course repository just after the Reading Day, and give it the Students, or "every Student", and a folder for the copies, outside any repository. It copies each shared folder, video, document or page a Student gave, with the list of its files and their hashes beside it, and reports each link that does not open and each Student who gave none. It writes to no Student. Run again for one Student, it leaves the other copies alone.

It then starts the transcription below by itself, has one subagent per Student read the copy into facts, with no level, and posts them with the Engine's `python -m app.posting copied-readings`, from a checkout of this repository set up as for the levels below. A Student whose videos are not all transcribed yet is named and not posted: run the skill again once the script has ended. The copied files never leave the machine.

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

## Propose and validate the Evidence reading's levels

```text
/feedback-letter:evidence-reading propose every Student
/feedback-letter:evidence-reading propose <login>,<login>
/feedback-letter:evidence-reading validate every Student
```

Run it from the Course repository, just after the Reading Day. `propose` compares each Student's facts with the Course's points, one subagent per Student, and posts a Reading Day level per point and a Provisional Band per Competency, marked proposed. `validate` shows them to the Instructor and posts what they approve or correct as a new record, marked validated. A validated Student is left alone by any later proposal.

It needs:

- **the Engine after version 0.2.2**, the first with `python -m app.posting records`: a checkout of this repository on the Instructor's machine, set up as for `python -m app read-repositories`. The skill posts with that command, never with `gh`.
- the Course folder, with each point's Banding Anchor somewhere in the Course repository. A point without one is still proposed, and named in the report.
- `python -m app read-repositories` run after the Reading Day: a Student's first record freezes the readings it rests on.
- `gh` signed in with read access to the Instance's Store repository and to the Students' repositories.

A Student whose evidence is not a GitHub repository is proposed once their Copied reading is posted. One still waiting for it, or whose Course has a Competency the Band rule does not apply to, gets no proposed record, and the report says why. One who gave nothing to read gets a record that says so. The working files hold Students' personal data: the skill keeps them outside any repository and gives their path, to delete once the grades are final.

The skill is in `skills/evidence-reading/`, its subagent in `agents/level-proposer.md`. It applies the same [band-rule.md](./skills/feedback-letter/band-rule.md) as the letter.

## What is in it

```text
plugins/feedback-letter/
├── .claude-plugin/plugin.json
├── agents/
│   ├── copy-reader.md                # reads one Student's copy into facts, posts nothing
│   ├── letter-drafter.md             # drafts one Student's letter, publishes nothing
│   └── level-proposer.md             # gathers one Student's facts and proposes their levels, posts nothing
├── scripts/
│   ├── copies.py                     # keeps the copies and the lists of their files, and deletes them
│   └── transcribe-videos.py          # transcribes a folder's videos and takes their frames
└── skills/
    ├── copy-evidence/
    │   ├── SKILL.md                  # copies what is not in a repository, starts the readers, posts, reports
    │   └── reading-the-copies.md     # what to read in a copy, and what a fact says
    ├── evidence-reading/
    │   ├── SKILL.md                  # sorts the Students, starts the proposers, checks, posts, reports
    │   ├── gathering-facts.md        # what can be seen, whose work it is and its date
    │   ├── proposing-levels.md       # from the facts to the levels, their reasons and the Bands
    │   ├── stored-evidence.md        # the record and the readings, as the Store keeps them
    │   └── validating.md             # shows the proposals, applies the Instructor's answer, posts it
    └── feedback-letter/
        ├── SKILL.md                  # gathers, starts the drafters, asks approval, lets rest, publishes
        ├── letter-v1.md              # version 1's shape and entries
        ├── letter-v2.md              # version 2's shape and entries, from the validated record
        ├── letter-v3.md              # version 3's final levels, shape and entries, after the Eval
        ├── frame-and-judgement.md    # every version's frame, its two voices and the Instructor's judgement
        ├── never-in-a-letter.md      # what no version holds
        ├── publishing.md             # the Student's one gist, and its mark in the Store
        ├── band-rule.md              # the one rule from the levels of a Competency's points to a Band
        └── reading-the-store.md      # how to read a Student's Sends with gh
```
